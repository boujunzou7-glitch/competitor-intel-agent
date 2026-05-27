from __future__ import annotations

import hashlib
import html
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path

from backend.core.config import settings
from backend.models.schemas import CompetitorSource, RawItem, SourceHealth, SourceTarget


class TextExtractingHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.title = ""
        self.heading = ""
        self._in_title = False
        self._in_heading = False
        self._ignored_depth = 0
        self._chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_name = tag.lower()
        if tag_name in {"script", "style", "noscript", "svg", "nav", "footer"}:
            self._ignored_depth += 1
        if tag_name == "title":
            self._in_title = True
        if tag_name in {"h1", "h2"} and not self.heading:
            self._in_heading = True

    def handle_endtag(self, tag: str) -> None:
        tag_name = tag.lower()
        if tag_name in {"script", "style", "noscript", "svg", "nav", "footer"} and self._ignored_depth:
            self._ignored_depth -= 1
        if tag_name == "title":
            self._in_title = False
        if tag_name in {"h1", "h2"}:
            self._in_heading = False

    def handle_data(self, data: str) -> None:
        if self._ignored_depth:
            return
        text = clean_text(data)
        if not text:
            return
        if self._in_title:
            self.title = clean_text(f"{self.title} {text}")
        if self._in_heading:
            self.heading = clean_text(f"{self.heading} {text}")
        if len(text) > 30:
            self._chunks.append(text)

    @property
    def content(self) -> str:
        return "\n".join(self._chunks[:40])


def clean_text(value: str) -> str:
    text = html.unescape(value or "")
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def fingerprint(source_id: str, title: str, url: str, content: str) -> str:
    raw = f"{source_id}|{title}|{url}|{content[:500]}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def fetch_url(url: str) -> str:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": settings.user_agent, "Accept": "text/html,application/rss+xml"},
    )
    with urllib.request.urlopen(req, timeout=settings.request_timeout_seconds) as resp:
        charset = resp.headers.get_content_charset() or "utf-8"
        return resp.read().decode(charset, errors="ignore")


def collect_from_html(source: CompetitorSource, target: SourceTarget) -> list[RawItem]:
    if not target.url:
        return []
    html = fetch_url(target.url)
    parser = TextExtractingHTMLParser()
    parser.feed(html)
    title = clean_text(parser.heading or parser.title) or f"{source.name} page update"
    content = clean_text(parser.content or html[:2000])
    return [
        RawItem(
            source_id=source.id,
            source_name=source.name,
            market=source.market,
            target_type=target.type,
            target_url=target.url or "",
            quality_tier=target.quality_tier,
            title=title,
            url=target.url,
            content=content,
            published_at=None,
            collected_at=datetime.utcnow().isoformat(),
            fingerprint=fingerprint(source.id, title, target.url, content),
        )
    ]


def _find_text(node: ET.Element, names: list[str]) -> str:
    for name in names:
        found = node.find(name)
        if found is not None and found.text:
            return clean_text(found.text)
    for child in node:
        local = child.tag.split("}")[-1]
        if local in names and child.text:
            return clean_text(child.text)
    return ""


def collect_from_rss(source: CompetitorSource, target: SourceTarget) -> list[RawItem]:
    if not target.url:
        return []
    xml_text = fetch_url(target.url)
    root = ET.fromstring(xml_text)
    nodes = root.findall(".//item") or root.findall(".//{http://www.w3.org/2005/Atom}entry")
    collected_at = datetime.utcnow().isoformat()
    items: list[RawItem] = []
    for node in nodes[:20]:
        title = _find_text(node, ["title"]) or f"{source.name} feed update"
        link = _find_text(node, ["link"])
        if not link:
            link_node = node.find("{http://www.w3.org/2005/Atom}link")
            link = link_node.attrib.get("href", "") if link_node is not None else ""
        url = link or target.url
        content = _find_text(node, ["description", "summary", "content", "encoded"])
        published = _find_text(node, ["pubDate", "published", "updated"])
        items.append(
            RawItem(
                source_id=source.id,
                source_name=source.name,
                market=source.market,
                target_type=target.type,
                target_url=target.url or "",
                quality_tier=target.quality_tier,
                title=title,
                url=url,
                content=content or title,
                published_at=published or None,
                collected_at=collected_at,
                fingerprint=fingerprint(source.id, title, url, content),
            )
        )
    return items


def collect_source(source: CompetitorSource) -> list[RawItem]:
    items, _ = collect_source_with_health(source)
    return items


def collect_source_with_health(source: CompetitorSource) -> tuple[list[RawItem], list[SourceHealth]]:
    collected: list[RawItem] = []
    health_rows: list[SourceHealth] = []
    for target in source.targets:
        started_at = datetime.utcnow().isoformat()
        target_url = target.url or ""
        try:
            if target.type == "html":
                items = collect_from_html(source, target)
            elif target.type == "rss":
                items = collect_from_rss(source, target)
            else:
                items = []
            collected.extend(items)
            health_rows.append(
                SourceHealth(
                    source_id=source.id,
                    source_name=source.name,
                    market=source.market,
                    target_type=target.type,
                    target_url=target_url,
                    quality_tier=target.quality_tier,
                    status="success",
                    collected_count=len(items),
                    error_message=None,
                    started_at=started_at,
                    finished_at=datetime.utcnow().isoformat(),
                )
            )
        except Exception as exc:
            print(f"[collector] skip {source.name} {target.type}: {exc}")
            health_rows.append(
                SourceHealth(
                    source_id=source.id,
                    source_name=source.name,
                    market=source.market,
                    target_type=target.type,
                    target_url=target_url,
                    quality_tier=target.quality_tier,
                    status="failed",
                    collected_count=0,
                    error_message=str(exc)[:500],
                    started_at=started_at,
                    finished_at=datetime.utcnow().isoformat(),
                )
            )
    return collected, health_rows

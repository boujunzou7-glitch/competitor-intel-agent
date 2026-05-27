from __future__ import annotations

import json
import re
import urllib.request
from datetime import datetime
from typing import Any

from backend.core.config import LLMProvider
from backend.core.config import settings
from backend.models.schemas import Insight


CATEGORY_RULES = {
    "生成式商品内容": ["image", "video", "copy", "description", "生成", "图片", "视频", "文案", "creative"],
    "营销投放": ["ads", "campaign", "creator", "affiliate", "discount", "促销", "达人", "营销"],
    "商家效率": ["seller", "merchant", "workflow", "automation", "admin", "商家", "自动化", "后台"],
    "搜索推荐": ["search", "recommend", "discovery", "ranking", "搜索", "推荐", "导购"],
    "数据洞察": ["analytics", "insight", "report", "dashboard", "shopifyql", "分析", "洞察"],
}

USER_SEGMENT_RULES = {
    "商家/卖家": ["seller", "merchant", "admin", "pos", "商家", "卖家"],
    "开发者/生态伙伴": ["developer", "api", "app", "partner", "cli", "开发者", "应用"],
    "创作者/达人": ["creator", "affiliate", "达人", "创作者"],
    "消费者/买家": ["customer", "buyer", "checkout", "消费者", "买家"],
}

MODULE_RULES = {
    "商品与内容生成": ["image", "video", "copy", "product", "variant", "商品", "文案", "图片"],
    "营销与增长": ["campaign", "discount", "ads", "affiliate", "促销", "投放", "增长"],
    "商家后台与自动化": ["admin", "workflow", "automation", "flow", "settings", "后台", "自动化"],
    "搜索推荐与导购": ["search", "recommend", "discovery", "checkout", "搜索", "推荐", "导购"],
    "数据分析与经营洞察": ["analytics", "dashboard", "report", "shopifyql", "数据", "分析"],
}

INTENT_RULES = {
    "提升商家效率": ["workflow", "automation", "admin", "settings", "faster", "效率", "自动化"],
    "提升转化与 GMV": ["discount", "checkout", "campaign", "conversion", "促销", "转化"],
    "增强生态开放": ["api", "developer", "partner", "cli", "app", "开发者", "生态"],
    "降低内容生产成本": ["image", "video", "copy", "creative", "生成", "素材"],
    "增强数据驱动经营": ["analytics", "shopifyql", "insight", "dashboard", "数据", "洞察"],
}

DISABLED_PROVIDERS: set[str] = set()


def analyze_item(item: dict) -> Insight:
    fact = fact_classifier_agent(item)
    strategy = product_strategy_agent(item, fact)
    evaluation = impact_evaluator_agent(item, fact, strategy)
    return compose_insight(item, fact, strategy, evaluation)


def fact_classifier_agent(item: dict) -> dict:
    """Agent 1: extract facts and classify the competitive signal."""
    ai = _run_llm_agent(
        "fact_classifier",
        """
你是竞品情报事实分类 Agent。只基于原文事实，不要做过度推断。
输出 JSON：
{
  "summary": "80字以内中文事实摘要",
  "category": "生成式商品内容/营销投放/商家效率/搜索推荐/数据洞察/综合动态",
  "user_segment": "商家/卖家/开发者/生态伙伴/创作者/达人/消费者/买家/综合",
  "product_module": "商品与内容生成/营销与增长/商家后台与自动化/搜索推荐与导购/数据分析与经营洞察/综合",
  "fact_score": 1-5
}
""",
        item,
    )
    if ai:
        return {
            "summary": _text(ai.get("summary")) or summarize_text(item["content"]),
            "category": _pick(ai.get("category"), list(CATEGORY_RULES), "综合动态"),
            "user_segment": _text(ai.get("user_segment")) or _match_label(item, USER_SEGMENT_RULES, "综合"),
            "product_module": _text(ai.get("product_module")) or _match_label(item, MODULE_RULES, "综合"),
            "fact_score": _score(ai.get("fact_score"), 3),
        }
    return {
        "summary": summarize_text(item["content"]),
        "category": _match_label(item, CATEGORY_RULES, "综合动态"),
        "user_segment": _match_label(item, USER_SEGMENT_RULES, "综合"),
        "product_module": _match_label(item, MODULE_RULES, "综合"),
        "fact_score": heuristic_fact_score(item),
    }


def product_strategy_agent(item: dict, fact: dict) -> dict:
    """Agent 2: turn the factual signal into PM interpretation."""
    ai = _run_llm_agent(
        "product_strategy",
        f"""
你是 AI 产品经理策略 Agent。请基于事实分类 Agent 的结果，判断竞品意图和我方启发。
事实结果：{json.dumps(fact, ensure_ascii=False)}
输出 JSON：
{{
  "competitor_intent": "提升商家效率/提升转化与GMV/增强生态开放/降低内容生产成本/增强数据驱动经营/综合",
  "pm_takeaway": "一句话 PM 判断",
  "inspiration": "对我方产品的启发，避免空泛",
  "suggested_actions": ["动作1", "动作2", "动作3"],
  "strategy_score": 1-5
}}
""",
        item,
    )
    if ai:
        return {
            "competitor_intent": _text(ai.get("competitor_intent")) or _match_label(item, INTENT_RULES, "综合"),
            "pm_takeaway": _text(ai.get("pm_takeaway")) or heuristic_takeaway(item, fact),
            "inspiration": _text(ai.get("inspiration")) or heuristic_inspiration(fact),
            "suggested_actions": _actions(ai.get("suggested_actions")) or heuristic_actions(fact),
            "strategy_score": _score(ai.get("strategy_score"), 3),
        }
    return {
        "competitor_intent": _match_label(item, INTENT_RULES, "综合"),
        "pm_takeaway": heuristic_takeaway(item, fact),
        "inspiration": heuristic_inspiration(fact),
        "suggested_actions": heuristic_actions(fact),
        "strategy_score": heuristic_strategy_score(item, fact),
    }


def impact_evaluator_agent(item: dict, fact: dict, strategy: dict) -> dict:
    """Agent 3: evaluate priority through weighted progressive scoring."""
    ai = _run_llm_agent(
        "impact_evaluator",
        f"""
你是影响评估 Agent。请结合事实和策略结果，给出优先级评分。
事实结果：{json.dumps(fact, ensure_ascii=False)}
策略结果：{json.dumps(strategy, ensure_ascii=False)}
评分口径：
- impact_score: 对产品团队值得跟进的程度
- confidence_score: 原文信息完整、可追溯、可判断的置信度
- opportunity_score: 是否值得进入机会池验证
输出 JSON：
{{
  "impact_score": 1-5,
  "confidence_score": 1-5,
  "opportunity_score": 1-5,
  "enter_opportunity_pool": true/false,
  "evaluator_score": 1-5
}}
""",
        item,
    )
    if ai:
        opportunity_score = _score(ai.get("opportunity_score"), 3)
        return {
            "impact_score": _score(ai.get("impact_score"), 3),
            "confidence_score": _score(ai.get("confidence_score"), 3),
            "opportunity_score": opportunity_score,
            "enter_opportunity_pool": bool(ai.get("enter_opportunity_pool", opportunity_score >= 4)),
            "evaluator_score": _score(ai.get("evaluator_score"), opportunity_score),
        }
    impact = heuristic_impact_score(item, fact, strategy)
    confidence = heuristic_confidence_score(item)
    opportunity = max(1, min(5, round((impact + strategy["strategy_score"]) / 2)))
    return {
        "impact_score": impact,
        "confidence_score": confidence,
        "opportunity_score": opportunity,
        "enter_opportunity_pool": opportunity >= 4 and confidence >= 3,
        "evaluator_score": opportunity,
    }


def compose_insight(item: dict, fact: dict, strategy: dict, evaluation: dict) -> Insight:
    agent_scores = {
        "fact_classifier": fact["fact_score"],
        "product_strategy": strategy["strategy_score"],
        "impact_evaluator": evaluation["evaluator_score"],
    }
    weighted = (
        0.4 * agent_scores["fact_classifier"]
        + 0.35 * agent_scores["product_strategy"]
        + 0.25 * evaluation["impact_score"]
    )
    impact_score = max(evaluation["impact_score"], round(weighted))
    return Insight(
        item_id=item["id"],
        source_name=item["source_name"],
        title=item["title"],
        url=item["url"],
        summary=fact["summary"],
        category=fact["category"],
        user_segment=fact["user_segment"],
        product_module=fact["product_module"],
        competitor_intent=strategy["competitor_intent"],
        impact_score=max(1, min(5, impact_score)),
        confidence_score=evaluation["confidence_score"],
        pm_takeaway=strategy["pm_takeaway"],
        inspiration=strategy["inspiration"],
        opportunity_score=evaluation["opportunity_score"],
        enter_opportunity_pool=evaluation["enter_opportunity_pool"],
        agent_scores=agent_scores,
        suggested_actions=strategy["suggested_actions"],
        created_at=datetime.utcnow().isoformat(),
    )


def _run_llm_agent(agent_name: str, instruction: str, item: dict) -> dict | None:
    providers = [provider for provider in settings.llm_providers() if provider.name not in DISABLED_PROVIDERS]
    if not providers:
        return None
    prompt = f"""
Agent: {agent_name}

{instruction}

标题：{item['title']}
来源：{item['source_name']}
链接：{item['url']}
内容：{item['content'][:settings.llm_max_chars]}
"""
    for provider in providers:
        parsed = _call_provider(provider, agent_name, prompt)
        if parsed:
            return parsed
    return None


def _call_provider(provider: LLMProvider, agent_name: str, prompt: str) -> dict | None:
    payload = {
        "model": provider.model,
        "messages": [
            {"role": "system", "content": "Return strict JSON only. Do not include markdown fences."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.15,
    }
    req = urllib.request.Request(
        f"{provider.base_url.rstrip('/')}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {provider.api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=settings.request_timeout_seconds) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        content = data["choices"][0]["message"]["content"]
        return _json_from_text(content)
    except Exception as exc:
        if "401" in str(exc) or "Unauthorized" in str(exc):
            DISABLED_PROVIDERS.add(provider.name)
        print(f"[analyzer] {agent_name} provider={provider.name} fallback: {exc}")
        return None


def _json_from_text(text: str) -> dict | None:
    cleaned = text.strip()
    cleaned = cleaned.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.S)
        if not match:
            return None
        return json.loads(match.group(0))


def summarize_text(text: str, limit: int = 220) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "..."


def _match_label(item: dict, rules: dict[str, list[str]], default: str) -> str:
    text = f"{item['title']} {item['content']}".lower()
    for label, words in rules.items():
        if any(word.lower() in text for word in words):
            return label
    return default


def heuristic_fact_score(item: dict) -> int:
    score = 3
    if item.get("quality_tier") == "high":
        score += 1
    if len(item.get("content", "")) > 700:
        score += 1
    return min(5, score)


def heuristic_strategy_score(item: dict, fact: dict) -> int:
    score = 3
    if fact["category"] != "综合动态":
        score += 1
    if fact["user_segment"] in {"商家/卖家", "开发者/生态伙伴"}:
        score += 1
    return min(5, score)


def heuristic_impact_score(item: dict, fact: dict, strategy: dict) -> int:
    text = f"{item['title']} {item['content']}".lower()
    score = 3
    if any(word in text for word in ["launch", "release", "new", "available", "beta", "上线", "发布", "开放"]):
        score += 1
    if fact["product_module"] in {"商家后台与自动化", "数据分析与经营洞察", "营销与增长"}:
        score += 1
    if strategy["competitor_intent"] == "综合":
        score -= 1
    return max(1, min(5, score))


def heuristic_confidence_score(item: dict) -> int:
    score = 2
    if item.get("url"):
        score += 1
    if item.get("quality_tier") == "high":
        score += 1
    if len(item.get("content", "")) > 500:
        score += 1
    return max(1, min(5, score))


def heuristic_takeaway(item: dict, fact: dict) -> str:
    return (
        f"{item['source_name']} 在「{fact['product_module']}」模块释放了「{fact['category']}」信号，"
        f"主要影响对象是{fact['user_segment']}，建议纳入同赛道能力对标。"
    )


def heuristic_inspiration(fact: dict) -> str:
    if fact["product_module"] == "商家后台与自动化":
        return "可评估是否把 AI 能力嵌入商家后台的高频任务流，而不是做成孤立工具入口。"
    if fact["product_module"] == "数据分析与经营洞察":
        return "可验证把经营数据转成可执行建议的 AI 分析助手，降低商家读数和决策成本。"
    if fact["product_module"] == "商品与内容生成":
        return "可围绕商品上新、素材生成和多渠道分发设计端到端内容生产链路。"
    return "可将该动态沉淀到竞品矩阵，继续观察其入口位置、使用门槛和商业化方式。"


def heuristic_actions(fact: dict) -> list[str]:
    return [
        f"拆解该能力在「{fact['product_module']}」中的入口、输入输出和目标用户。",
        "补充竞品截图、文档说明和用户反馈，区分已上线能力与宣发概念。",
        "评估是否进入机会池：明确用户痛点、验证成本、成功指标和最小实验方案。",
    ]


def _score(value: Any, default: int) -> int:
    try:
        return max(1, min(5, int(round(float(value)))))
    except (TypeError, ValueError):
        return default


def _text(value: Any) -> str:
    return str(value or "").strip()


def _pick(value: Any, allowed: list[str], default: str) -> str:
    text = _text(value)
    return text if text in allowed else default


def _actions(value: Any) -> list[str]:
    if isinstance(value, list):
        return [_text(item) for item in value if _text(item)][:5]
    if isinstance(value, str):
        return [line.strip("- ").strip() for line in value.splitlines() if line.strip()][:5]
    return []

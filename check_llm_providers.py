from __future__ import annotations

import json
import urllib.request

from backend.core.config import settings


def check_provider(provider) -> dict:
    payload = {
        "model": provider.model,
        "messages": [
            {"role": "system", "content": "Return strict JSON only."},
            {"role": "user", "content": '{"ping":"ok"} 请原样返回 JSON，并增加字段 provider_ok=true。'},
        ],
        "temperature": 0,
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
        return {"provider": provider.name, "ok": True, "model": provider.model, "sample": content[:200]}
    except Exception as exc:
        return {"provider": provider.name, "ok": False, "model": provider.model, "error": str(exc)}


def main() -> None:
    providers = settings.llm_providers()
    if not providers:
        print("No providers configured. Fill QWEN_API_KEY, OPENAI_API_KEY, or DEEPSEEK_API_KEY in .env.")
        return
    for provider in providers:
        print(json.dumps(check_provider(provider), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

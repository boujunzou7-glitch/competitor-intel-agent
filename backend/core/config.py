from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - optional during very early setup
    load_dotenv = None


PROJECT_DIR = Path(__file__).resolve().parents[2]

if load_dotenv:
    load_dotenv(PROJECT_DIR / ".env")


@dataclass(frozen=True)
class LLMProvider:
    name: str
    api_key: str
    base_url: str
    model: str


@dataclass(frozen=True)
class Settings:
    app_name: str = "Competitor Intel Agent"
    database_path: Path = PROJECT_DIR / "data" / "intel.db"
    sources_path: Path = PROJECT_DIR / "config" / "sources.json"
    reports_dir: Path = PROJECT_DIR / "reports"
    sample_dir: Path = PROJECT_DIR / "data" / "samples"
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_base_url: str = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    qwen_api_key: str = os.getenv("QWEN_API_KEY", "")
    qwen_base_url: str = os.getenv("QWEN_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")
    qwen_model: str = os.getenv("QWEN_MODEL", "qwen-plus")
    openrouter_api_key: str = os.getenv("OPENROUTER_API_KEY", "")
    openrouter_base_url: str = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
    openrouter_minimax_model: str = os.getenv("OPENROUTER_MINIMAX_MODEL", "minimax/minimax-m2.5:free")
    openrouter_gpt_oss_model: str = os.getenv("OPENROUTER_GPT_OSS_MODEL", "openai/gpt-oss-120b:free")
    openrouter_qwen_model: str = os.getenv("OPENROUTER_QWEN_MODEL", "qwen/qwen3-4b:free")
    openrouter_deepseek_model: str = os.getenv(
        "OPENROUTER_DEEPSEEK_MODEL",
        "deepseek/deepseek-r1-0528:free",
    )
    openrouter_free_model: str = os.getenv("OPENROUTER_FREE_MODEL", "openrouter/free")
    deepseek_api_key: str = os.getenv("DEEPSEEK_API_KEY", "")
    deepseek_base_url: str = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
    deepseek_model: str = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
    llm_provider_order: str = os.getenv(
        "LLM_PROVIDER_ORDER",
        "openrouter_minimax,openrouter_gpt_oss,openrouter_qwen,openrouter_free",
    )
    webhook_url: str = os.getenv("DISTRIBUTION_WEBHOOK_URL", "")
    user_agent: str = os.getenv(
        "CRAWLER_USER_AGENT",
        "CompetitorIntelAgent/0.1 (+local product research project)",
    )
    request_timeout_seconds: int = int(os.getenv("REQUEST_TIMEOUT_SECONDS", "20"))
    llm_max_chars: int = int(os.getenv("LLM_MAX_CHARS", "1600"))

    def llm_providers(self) -> list[LLMProvider]:
        registry = {
            "openrouter_minimax": LLMProvider(
                "openrouter_minimax",
                self.openrouter_api_key,
                self.openrouter_base_url,
                self.openrouter_minimax_model,
            ),
            "openrouter_gpt_oss": LLMProvider(
                "openrouter_gpt_oss",
                self.openrouter_api_key,
                self.openrouter_base_url,
                self.openrouter_gpt_oss_model,
            ),
            "openrouter_qwen": LLMProvider(
                "openrouter_qwen",
                self.openrouter_api_key,
                self.openrouter_base_url,
                self.openrouter_qwen_model,
            ),
            "openrouter_deepseek": LLMProvider(
                "openrouter_deepseek",
                self.openrouter_api_key,
                self.openrouter_base_url,
                self.openrouter_deepseek_model,
            ),
            "openrouter_free": LLMProvider(
                "openrouter_free",
                self.openrouter_api_key,
                self.openrouter_base_url,
                self.openrouter_free_model,
            ),
            "qwen": LLMProvider("qwen", self.qwen_api_key, self.qwen_base_url, self.qwen_model),
            "openai": LLMProvider("openai", self.openai_api_key, self.openai_base_url, self.openai_model),
            "deepseek": LLMProvider(
                "deepseek",
                self.deepseek_api_key,
                self.deepseek_base_url,
                self.deepseek_model,
            ),
        }
        providers: list[LLMProvider] = []
        for name in [part.strip().lower() for part in self.llm_provider_order.split(",") if part.strip()]:
            provider = registry.get(name)
            if provider and provider.api_key:
                providers.append(provider)
        return providers


settings = Settings()

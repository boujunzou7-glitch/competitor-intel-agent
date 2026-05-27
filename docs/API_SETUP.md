# API 接入说明

当前项目使用 OpenAI-compatible `/chat/completions` 协议。你可以同时配置 OpenRouter 免费模型、Qwen、OpenAI、DeepSeek，系统会按 `LLM_PROVIDER_ORDER` 的顺序依次尝试；某个供应商鉴权失败或请求失败，会自动切换到下一个供应商，最后仍保留规则兜底。

## 零预算推荐配置

`.env` 示例：

```env
LLM_PROVIDER_ORDER=openrouter_gpt_oss,openrouter_free,openrouter_minimax,openrouter_qwen

OPENROUTER_API_KEY=你的OpenRouter Key
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
OPENROUTER_GPT_OSS_MODEL=openai/gpt-oss-120b:free
OPENROUTER_MINIMAX_MODEL=minimax/minimax-m2.5:free
OPENROUTER_QWEN_MODEL=qwen/qwen3-next-80b-a3b-instruct:free
OPENROUTER_FREE_MODEL=openrouter/free
```

这组配置只使用 OpenRouter 免费模型。不要把 `qwen/openai/deepseek` 放进 `LLM_PROVIDER_ORDER`，就不会调用官方付费模型。

## 可选：官方或试用额度配置

```env
LLM_PROVIDER_ORDER=openrouter_qwen,openrouter_deepseek,openrouter_free,qwen,deepseek,openai

QWEN_API_KEY=你的百炼DashScope Key
QWEN_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
QWEN_MODEL=qwen-plus

OPENAI_API_KEY=你的OpenAI Key
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4.1-mini

DEEPSEEK_API_KEY=你的DeepSeek Key
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
```

## OpenRouter 免费模型

## Qwen / 阿里云百炼

国内北京区域：

```env
QWEN_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
QWEN_MODEL=qwen-plus
```

国际版可用：

```env
QWEN_BASE_URL=https://dashscope-intl.aliyuncs.com/compatible-mode/v1
```

## OpenAI 官方

```env
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4.1-mini
```

## DeepSeek

```env
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
```

## 分发 Webhook

如果你要把报告发到飞书、企业微信、Slack 等工具，配置：

```env
DISTRIBUTION_WEBHOOK_URL=https://...
```

当前发送格式：

```json
{
  "text": "报告 Markdown 内容",
  "report_path": "本地报告路径"
}
```

不同平台的 webhook 格式可能不完全一样，后续可以在 `backend/services/distributor.py` 中按平台扩展适配器。

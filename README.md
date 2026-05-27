# Competitor Intel Agent

## 页面展示

![Competitor Intel Agent 工作台预览](docs/assets/dashboard-preview.png)

面向 AI 产品经理的竞品情报项目：以国内电商 AIGC / 商家工具市场为主，海外平台作为 benchmark，自动抓取竞品 changelog、博客、RSS 和宣发页，统一归档去重，并按固定周期生成竞品动态报告。

这个项目参考了本地 `参考` 项目的思路，但改成 Python/FastAPI 技术栈：

- `Agent 流水线`：采集 -> 去重入库 -> AI/规则分析 -> 报告生成 -> 分发
- `RAG/引用意识`：每条洞察保留来源链接，报告可追溯
- `技能化模板`：报告结构面向 AI 产品经理工作流，而不是泛泛摘要
- `安全降级`：没有 API Key 时仍可用规则分析跑通演示
- `可扩展数据源`：RSS、HTML 页面，后续可扩展 GitHub release、X/公众号、飞书文档

## 产品定位

**一句话**：帮 AI 产品经理优先跟踪国内竞品 AI 能力更新，并用海外平台做对照，把零散宣发信息变成可行动的产品洞察。

适合放在简历上的表述：

> 设计并实现面向国内电商 AIGC 市场的竞品情报 AI Agent，自动采集京东言犀、抖音电商、巨量引擎、百度智能云曦灵等国内公开动态，并以 Shopify、Amazon、Adobe 等海外平台作为 benchmark，完成去重归档、多 Agent 赛道分类、影响评分、PM takeaway 生成和周期报告输出。

## 当前 MVP 能力

- 监控源配置：`config/sources.json`
- 真实公开源采集：默认配置使用官方 changelog、release notes 和新闻稿页面
- SQLite 存储：`data/intel.db`
- AI 分析：
  - 已配置 `OPENAI_API_KEY`：调用 OpenAI 兼容 `/chat/completions`
  - 未配置：使用启发式规则生成分类、影响分和行动建议
- Markdown 报告：输出到 `reports/`
- 分发预留：`DISTRIBUTION_WEBHOOK_URL`
- Web 工作台：查看监控源、洞察、报告并手动运行流水线

## 架构

```text
竞品数据源
  ├─ RSS / changelog
  └─ HTML 宣发页
        ↓
Collector 采集器
        ↓
SQLite 去重归档
        ↓
Analyzer AI/规则混合分析
        ↓
Reporter 周期报告生成
        ↓
Distributor Webhook 分发
        ↓
Web 工作台 / 简历演示
```

## 快速开始

### 1. 安装依赖

```bash
cd competitor-intel-agent
pip install -r requirements.txt
```

### 2. 可选：配置 API Key

复制 `.env.example` 为 `.env`，填入你的模型配置。零预算建议先用 OpenRouter 免费模型：

```env
LLM_PROVIDER_ORDER=openrouter_gpt_oss,openrouter_free,openrouter_minimax,openrouter_qwen

OPENROUTER_API_KEY=你的OpenRouter Key
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
OPENROUTER_GPT_OSS_MODEL=openai/gpt-oss-120b:free
OPENROUTER_MINIMAX_MODEL=minimax/minimax-m2.5:free
OPENROUTER_QWEN_MODEL=qwen/qwen3-next-80b-a3b-instruct:free
OPENROUTER_FREE_MODEL=openrouter/free
```

填好后可以先检查模型连接：

```bash
python check_llm_providers.py
```

### 3. 运行一次流水线

```bash
python run_pipeline.py --days 7
```

运行后会生成：

- `data/intel.db`
- `reports/competitor_report_*.md`

### 4. 启动 Web 工作台

```bash
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8010
```

浏览器打开：

```text
http://127.0.0.1:8010
```

### 5. 可选：每日定时运行

```bash
python scheduler.py --hour 9 --minute 0 --days 7
```

Windows 上也可以把 `python run_pipeline.py --days 7` 配到“任务计划程序”，按天或按周执行。

## API

| 方法 | 路径 | 说明 |
|---|---|---|
| `GET` | `/api/health` | 健康检查 |
| `GET` | `/api/stats` | 仪表盘统计 |
| `GET` | `/api/sources` | 数据源列表 |
| `GET` | `/api/items` | 原始动态 |
| `GET` | `/api/insights` | AI 洞察 |
| `POST` | `/api/run` | 运行采集分析流水线 |
| `POST` | `/api/reports` | 生成报告 |
| `GET` | `/api/reports/latest` | 最新报告 Markdown |
| `POST` | `/api/reports/latest/distribute` | 分发最新报告 |

## 如何接入真实竞品源

编辑 `config/sources.json`：

```json
{
  "sources": [
    {
      "id": "competitor_a",
      "name": "Competitor A",
      "domain": "example.com",
      "category": "ecommerce_ai",
      "priority": 5,
      "targets": [
        {
          "type": "rss",
          "url": "https://example.com/changelog/rss.xml"
        },
        {
          "type": "html",
          "url": "https://example.com/blog/product-updates"
        }
      ]
    }
  ]
}
```

当前默认接入的数据源均为公开官方页面，国内优先、海外对照：

- 国内：京东言犀、抖音电商罗盘、抖音电商学习中心、抖店官网、巨量引擎产品矩阵、百度智能云曦灵
- 海外：Shopify Changelog、Shopify Developer Changelog、Amazon Seller Assistant AI、Adobe Express Release Notes

后续建议继续接入的数据源：

- Shopify、Amazon Seller、TikTok Shop、Temu/Shein 商家工具、Canva、Adobe Express
- AI 商品图、AI 视频、智能投放、智能客服、搜索推荐、商家数据洞察
- 竞品官网 changelog、博客 RSS、帮助中心 release note、公开活动页

## 后续 Roadmap

- 定时任务：APScheduler / GitHub Actions 每日自动跑
- RAG：把原始动态向量化，支持“问最近 30 天商品图方向变化”
- 账号体系：保存用户关注赛道和报告偏好
- 多渠道分发：飞书、企业微信、Slack、邮件
- 评估体系：命中率、重复率、报告采纳率、行动建议转化率
- 前端增强：趋势图、竞品矩阵、机会池 Kanban

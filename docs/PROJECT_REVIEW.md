# Competitor Intel Agent 项目复盘

## 项目定位

这是一个面向 AI 产品经理的竞品情报工作台，核心目标是把分散在公开网页、changelog、release note、产品页里的竞品动态，自动转化为可追踪、可归档、可复盘、可生成报告的产品情报资产。

当前定位为：国内电商 AIGC 市场优先，海外平台作为 benchmark 对照。

## 当前流程

1. 在 `config/sources.json` 配置真实公开监控源，区分 `domestic` 和 `overseas`。
2. Collector 采集 RSS / HTML 页面，写入 `raw_items`，并记录 source health。
3. SQLite 通过 fingerprint 做去重，避免重复入库。
4. Analyzer 使用 multi-agent 结构生成洞察：
   - 事实分类 Agent：判断动态类型、赛道和基础摘要。
   - 产品策略 Agent：判断用户对象、产品模块、竞品意图和 PM takeaway。
   - 影响评估 Agent：给出影响分、机会分、置信度和行动建议。
5. Web 工作台支持查看监控源、采集健康、洞察列表、详情弹窗、市场/来源/分类筛选。
6. Reporter 生成 Word / Markdown 报告，报告用于个人复盘、产品例会和机会池更新。

## 本次改进

1. 报告从“动态罗列”升级为“PM 决策报告”。
   - 新增本期仪表盘。
   - 新增执行摘要。
   - 强化国内市场优先观察。
   - 保留海外 benchmark 对照。
   - 新增趋势与机会池、风险与不确定性、下周期行动清单、证据附录。

2. 新增自动报告生成命令。
   - 文件：`generate_report.py`
   - 支持 `docx`、`md`、`both` 三种输出。
   - 支持周期、市场、影响分和是否刷新采集。

3. 修复最新报告读取逻辑。
   - 如果最新报告是 Word 文件，接口不再按文本强读，避免编码错误。

## 自动生成报告命令

生成近 30 天国内优先、海外对照的 Word + Markdown 报告：

```bash
python generate_report.py --days 30 --cycle custom --market all --min-impact 3 --format both
```

如果需要先刷新公开网页数据，再生成报告：

```bash
python generate_report.py --days 7 --cycle weekly --market all --min-impact 3 --format both --refresh --analyze-limit 20
```

注意：刷新公开网页和调用模型 API 需要本机网络权限。

## 后续建议

1. 增加“机会池”页面，把高机会分洞察沉淀成可管理的 backlog。
2. 增加趋势图：按周展示赛道、模块、竞品源的变化。
3. 增加来源可靠性评分：把抓取成功率、是否官方源、是否有原文链接纳入置信度。
4. 增加报告订阅：每日/每周定时生成并通过飞书、企业微信或邮件发送。
5. 增加人工反馈闭环：用户可以标记洞察是否有价值，用来反向优化评分规则。

# Harvest Box

**周箱分配工作台：把本周实收、箱型订单、暂停/忌口、缺菜替换、确认装箱和拣货单放在同一张台面上。**

Harvest Box 只处理一个具体时刻：今天少两筐菜，先知道哪一箱要换、换多少、谁去取。输入是社区农场手里的本周清单，输出是一份能打印、能导出、能复核的拣货单。

## 内置样例

打开 `/` 或 `/app`，可以直接进入内置样例周。样例包含八户、两档箱型（V1 小盒 / V2 家庭盒）、一户暂停、一户不吃香菜，以及一次胡萝卜临时缺菜：

- 有效箱 **7**
- 暂停 **1**（孙家，不占库存）
- 发生替换 **1**（郑家的 2 kg 胡萝卜换白萝卜）
- 待处理 **0**

页面、总拣货 CSV、逐箱 CSV 和 Markdown 都从同一份 `build_report()` 计算生成，不是静态效果图。

## AI 装箱复核（v0.1.5）

本周箱单生成后，可以从周工作台点「AI 复核本周装箱」。复核先显示发送范围，确认后才调用模型；模型只读应用层整理过的周单摘要和只读工具结果，不能改库存、订单、替换规则或确认状态。

- **规划**：`harvest_context → shortage_basis → box_context → finish`，最多 5 步；干净周直接 `harvest_context → finish`。工具不接受任意路径、SQL、URL 或未登记客户 ID。
- **判断**：有未处理缺口时风险至少 high，只有替换时至少 medium；领域层强制下限，模型不能把差异说成全部一致。
- **解释**：先插入领域层计算的箱数、暂停、替换和缺口，再解释受影响客户，不改写数字。
- **生成**：生成可编辑的装箱处置备忘录；保存带 revision，旧页面返回 409 并保留输入，可直接再次保存；可导出 Markdown。

发送范围不含客户联系方式、地址、自由文本备注、模型 Key、设置文件和服务器路径。完整能力与边界见 [`docs/AI_CAPABILITIES.md`](docs/AI_CAPABILITIES.md)。

## 跑起来

```powershell
uv sync --locked
uv run python -m harvest_box web --port 8000
```

打开 `http://127.0.0.1:8000`。数据库默认 `data/harvest-box.db`，可用 `HARVEST_BOX_DB` 覆盖；启动时由 Alembic 升级，旧库会保留已有记录。

也可以跑一次命令行样例：

```powershell
uv run python -m harvest_box demo
```

## 主流程

1. **登记实收**：每批一个唯一批号、蔬菜名、kg 数量、日期和来源；重复批号直接拒绝。
2. **核对订单**：每户选择箱型；暂停户不占库存；忌口支持「不要香菜」「香菜」等写法。
3. **按规则替换**：库存不足先走替换规则，例如胡萝卜 → 白萝卜；替换后仍有缺口会进入待处理。
4. **确认装箱**：只有 0 个未处理缺口时才能确认；确认后记录确认人和本地时间，并锁定本周的实收、订单、替换和箱型写入；要调整需新建一张周单。
5. **打印/导出**：总拣货表按蔬菜汇总，逐箱清单按客户勾箱；可导出 `picking.csv`、`boxes.csv`、`picking.md`。

所有写操作都带 `base_revision`。两个标签页同时提交时，旧页面会得到 409「页面已更新」，不会静默覆盖新数据。

## 页面

| 页面 | 路径 | 用途 |
| --- | --- | --- |
| 落地页 | `/` | 用途、样例指标、开始入口 |
| 本周装箱台 | `/app` | 新建样例周 / 空白周、CSV 或 AI 草稿导入、最近周 |
| 周工作台 | `/app/sessions/{id}` | 库存票、逐箱卡片、替换/待处理、确认、补录、AI 复核入口 |
| AI 复核确认 | `/app/sessions/{id}/review` | 发送范围确认、开始复核 |
| AI 复核结果 | `/app/reviews/{id}` | 判断、解释、工具轨迹、备忘录保存 |
| 复核导出 | `/app/reviews/{id}.md` | 带判断、引用和备忘录的 Markdown |
| 拣货单 | `/app/sessions/{id}/picking` | 可打印总拣货表、逐箱清单 |
| 总拣货 CSV | `/app/sessions/{id}/picking.csv` | 按蔬菜汇总 |
| 逐箱 CSV | `/app/sessions/{id}/boxes.csv` | 每户每箱明细 |
| Markdown | `/app/sessions/{id}/picking.md` | 组合报告，便于粘贴归档 |
| 历史周 | `/app/records` | 新周单与旧 CSV 记录 |
| AI 助手 | `/app/assistant` | 文本 → 候选字段，人工确认后建周 |
| 模型设置 | `/app/settings/ai` | OpenAI 兼容 Base URL、模型名、加密 Key |
| 个人主页 / 设置 | `/app/me`、`/app/settings` | 本机身份与显示偏好 |
| 帮助 | `/help` | 流程、数据位置、失败恢复、边界 |

## 数据与导出

- 周单状态存在 SQLite 的 `records` 表，`kind=harvest-box-session`，`fields` 保存完整状态和 `revision`，`result` 保存最近一次报告快照。
- AI 复核存在同一张表，`kind=harvest-box-review`；`fields.revision` 用于备忘录保存冲突校验，旧页面提交返回 409。
- 旧版 `/app/run` 和 `kind=harvest-box` 记录仍保留，旧 CSV / Markdown 链接可继续打开。
- 导出直接从当前状态重算，不依赖页面缓存；确认后导出会带上确认人和确认时间。
- v0.1.5 仍只支持 kg；遇到非 kg 会明确报错，不会静默换算。

## AI 边界

AI 助手通过 OpenAI 兼容的 `/chat/completions` 提取候选字段，每条仍标「待确认」；保存必须回到工作台走领域校验。未配置、鉴权失败、限流、超时或 JSON 不合法时保留原文，用户可手填继续；不会用本地规则假装模型结果。Key 以 Fernet 密文本机保存，页面只显示末四位。CI 不调用第三方模型，真实模型连接需要使用者自己的 Key 验证。

v0.1.5 的 AI 复核使用同一适配器，但发送的是装箱结果而不是原始表单：模型只读 `harvest_context`、`shortage_basis`、`box_context` 三个工具，输出判断、解释和备忘录草稿；风险下限、计数和可确认性由领域层计算。备忘录保存走 `expected_revision`，不会自动确认出库。复核边界见 [`docs/AI_CAPABILITIES.md`](docs/AI_CAPABILITIES.md)。

## 工程

FastAPI + Jinja + SQLite + SQLAlchemy + Alembic + Pydantic + Typer，Python ≥3.10。分层为 `domain/`、`app/`、`ports/`、`adapters/`、`iface/`；页面与导出共用领域报告。

```powershell
uv run ruff check .
uv run mypy harvest_box
uv run pytest
uv run alembic upgrade head
```

## 已知边界

- 本地单机版，无多用户登录；身份与偏好默认存 `data/settings.json`，可用 `HARVEST_BOX_SETTINGS` 指向隔离文件做截图或测试。
- 不包含支付、配送路线、真实客户账号或云端多租户。
- 样例是合成种子，不是真实农场数据；真实用户试用与收费假设尚未验证。
- 没有可用替换且库存不足时，系统会保留缺口并阻止确认，不会自动凑数。

## 界面证据

以下为本机实跑、Playwright 驱动 Edge 按真实视口截取的页面，不是效果图：

![落地页 1280](assets/shots/harvest-box-v0.1.3-landing-1280.png)

![周工作台 1280](assets/shots/harvest-box-v0.1.3-session-1280.png)

![周工作台 390](assets/shots/harvest-box-v0.1.3-session-390.png)

设置页保存与刷新（v0.1.4，独立设置文件实跑）：

![设置页保存后 1280](assets/shots/harvest-box-v0.1.4-settings-saved-1280.png)

![设置页保存后 390](assets/shots/harvest-box-v0.1.4-settings-saved-390.png)

AI 复核（v0.1.5，本地 OpenAI 兼容测试桩 + Edge）：

![复核前发送范围确认 1280](assets/shots/harvest-box-v0.1.5-review-consent-1280.png)

![AI 复核主页面 1280](assets/shots/harvest-box-v0.1.5-review-1280.png)

![保存备忘录后 1280](assets/shots/harvest-box-v0.1.5-review-saved-1280.png)

![旧页面保存 409 1280](assets/shots/harvest-box-v0.1.5-review-conflict-409-1280.png)

![冲突恢复后再次保存 1280](assets/shots/harvest-box-v0.1.5-review-recovered-1280.png)

![复核页手机 390](assets/shots/harvest-box-v0.1.5-review-390.png)

- 桌面 1280、平板 768、手机 390 / 360 均已跑主流程；360 下正文不横向溢出。
- 另有拣货单、历史周、设置页和异常态截图，见 `assets/shots/` 与 `docs/UI-EVIDENCE.md`。
- 截图对应的测试、视口和哈希记录在 `assets/evidence/harvest-box-v0.1.3-ui.json`；v0.1.4 设置页保存/刷新记录在 `assets/evidence/harvest-box-v0.1.4-settings.json`；v0.1.5 AI 复核对齐记录在 `assets/evidence/harvest-box-v0.1.5-review-ui.json`。
- v0.1.5 的工具分支证据在 `assets/evidence/harvest-box-v0.1.5-plan-branches.json`；导出 Markdown 在 `assets/evidence/harvest-box-v0.1.5-review.md`。
- v0.1.4 的同提交 CI、Release 资产和复算哈希见 `docs/RELEASE-EVIDENCE-v0.1.4.md`；v0.1.5 的验证见 `docs/V0.1.5-VERIFICATION.md`，发布证据见 `docs/RELEASE-EVIDENCE-v0.1.5.md`。

## 作者

Mario Baber · 邮箱 MarioBaber@outlook.com

MIT License。

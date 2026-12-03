# 变更记录

## 0.1.6 · 2026-12-03

- 按 R2 增加可恢复的 AI 复核任务：每次模型/工具调用成功即写 `records`（kind=`harvest-task`）检查点；进程退出或请求中断后从第一个未完成调用继续，已完成的工具步骤不重复执行。
- 任务支持暂停恢复、取消、幂等键（箱单 id + revision）、并发 `version` 条件写、8 次成功模型调用/15 分钟预算；目的地/模型/Key 指纹变化停在 `config_changed`。
- 按 R4 把模型调用移入线程池，避免同步 httpx 阻塞 FastAPI 事件循环。
- 按 R8 在确认页和任务页显示本次请求目的地主机与模型名。
- 版本 `0.1.5 → 0.1.6`。

## 0.1.5 · 2026-12-02

- 新增 AI 装箱复核：发送范围确认、只读工具规划、风险判断、业务解释和装箱处置备忘录。
- 新增 `harvest_context`、`shortage_basis`、`box_context`、`finish` 四个只读工具；拒绝任意路径、SQL、URL、未登记客户 ID 和多余参数。
- 判断风险由领域层设下限：有未处理缺口至少 high，只有替换至少 medium；引用只接受可定位的指标、箱、库存行和工具步号。
- 解释先插入领域层计算的箱数/暂停/替换/缺口事实，再补充受影响客户，不改写数量。
- 备忘录可编辑保存和导出 Markdown；保存带 `expected_revision`，旧页面返回 409 并保留输入，可直接再次保存。
- 新增 `/app/sessions/{id}/review`、`/app/reviews/{id}`、`/app/reviews/{id}/memo`、`/app/reviews/{id}.md`；复核记录使用 `kind=harvest-box-review`。
- 新增四条复核测试，总测试 27 条；新增本地 OpenAI 兼容测试桩、6 张同提交 UI 截图、工具分支证据和 v0.1.5 文档。

## 0.1.4 · 2026-12-01

- 设置页保存改为 POST 303 到 `/app/settings?saved=1`，保存后显示「设置已保存」提示；去掉查询串刷新后提示消失，称呼和单位仍保留。
- 新增 `HARVEST_BOX_SETTINGS` 环境变量，便于用隔离设置文件做保存/刷新证据，不污染日常设置。
- 包级 mypy 进入 dev 依赖和 CI：`uv run mypy harvest_box` 检查 20 个源文件，修掉 `PRODUCT`、表单上传和 revision 类型问题。
- 新增四条设置保存/刷新同提交 Edge 截图和 UI JSON。

## 0.1.3 · 2026-11-30

- 重做周工作台：库存票、逐箱卡片、替换记录、待处理和确认放在同屏；桌面双列、手机单列。
- 新增周一档状态机（`week_of`、`box_types`、`stock`、`customers`、`substitutes`、`confirmed_at`），页面、CSV 和 Markdown 共用 `build_report()`。
- 新样例覆盖八户、两档箱型、一户暂停、一户忌口和一次胡萝卜缺菜：7 个有效箱、1 户暂停、1 箱替换白萝卜、0 箱待处理。
- 新路由 `/app/sessions/{id}`、`.../picking`、`.../picking.csv`、`.../boxes.csv`、`.../picking.md`；旧 `/app/run` 和旧记录链接保留兼容。
- 所有写操作带 revision，SQLite `BEGIN IMMEDIATE` 比较后整快照写入；过期页面返回 409。
- 确认前必须处理完全部缺菜；确认后锁定确认人和本地时间，本周实收/订单/替换/箱型写入返回 400「已确认」，导出带确认信息。
- Alembic 建表幂等，旧库启动自动升级；新增数据库 revision 冲突测试。
- 补充 v0.1.3 截图、UI JSON、种子/确认导出和异常证据。

## 0.1.1 · 2026-11-29

- 新增独立模型设置页 `/app/settings/ai`：OpenAI 兼容 Base URL、模型名、Key；Key 以 Fernet 密文本机保存，页面只显示末四位。
- 保存配置不请求模型；测试连接才发一次最小请求，失败码进页面。
- AI 助手改为真实模型适配器：只提出字段候选，每条标“待确认”；无模型/超时/JSON 错误保留原文，不再用本地规则假装 AI。
- 工作台顶部显示最近处理摘要，并加入“让 AI 帮我填”入口。
- CI 使用 `set -o pipefail`，pytest 失败码不被 `tee` 吞掉；同提交 JUnit 写入 job summary 和公开日志。
- 边界：真实模型连接与真实用户试用仍需你用自己的 Key/真实任务验证；不以开发者 Key 代验。

## 0.1.0 · 2026-11-28

- 首个可运行版本：周箱分配主流程、Web 工作台、CLI、SQLite 持久化与导出。
- 样例：1 箱有缺菜。

# UI 证据 · v0.1.3 / v0.1.4 / v0.1.5

## v0.1.5 AI 复核

v0.1.5 的 6 张截图由 Playwright 驱动 Microsoft Edge，在本机 uvicorn + `scripts/local_openai_stub.py` 上实跑；测试桩只做固定决策，不是语言模型。使用隔离数据库和设置文件，避免污染日常数据。脚本 `scripts/capture_review_v015.py` 可复跑，原始指标在 `assets/evidence/harvest-box-v0.1.5-review-ui.json`。

| 文件 | 视口宽 | scrollWidth/clientWidth | 页面与结果 |
| --- | ---: | --- | --- |
| `assets/shots/harvest-box-v0.1.5-review-consent-1280.png` | 1280 | 1280/1280 | 复核前发送范围确认 |
| `assets/shots/harvest-box-v0.1.5-review-1280.png` | 1280 | 1280/1280 | 高风险复核：2 箱替换、1 箱缺口、4 步工具轨迹 |
| `assets/shots/harvest-box-v0.1.5-review-saved-1280.png` | 1280 | 1280/1280 | 保存备忘录后，显示已保存 banner |
| `assets/shots/harvest-box-v0.1.5-review-conflict-409-1280.png` | 1280 | 1280/1280 | 旧页面保存 409，保留本次输入并回填 revision 2 |
| `assets/shots/harvest-box-v0.1.5-review-recovered-1280.png` | 1280 | 1280/1280 | 用当前 revision 再次保存成功 |
| `assets/shots/harvest-box-v0.1.5-review-390.png` | 390 | 390/390 | 手机单列：判断、引用、工具轨迹和备忘录均可见 |

JSON 检查全部为 true：发送范围可见、AI 入口、风险 high、判断/解释/工具轨迹、`shortage_basis`/`box_context`、备忘录、4 步轨迹、409、输入保留、当前 revision 2、恢复保存、手机提示、Markdown 导出。所有截图的 `doc_scroll_width` 与 `body_scroll_width` 均等于视口宽。工具分支证据在 `assets/evidence/harvest-box-v0.1.5-plan-branches.json`：有问题样例走 4 步、齐套样例走 2 步；导出 Markdown 在 `assets/evidence/harvest-box-v0.1.5-review.md`。

## v0.1.4 设置页保存与刷新

v0.1.4 补的是设置页「保存后提示、刷新后保留」的可见证据。4 张截图由 Playwright 驱动 Microsoft Edge，在独立设置文件（`HARVEST_BOX_SETTINGS=data/settings-v014-evidence.json`）上实跑，避免把测试写入的称呼当产品默认；脚本 `scripts/capture_settings_v014.py` 可复跑，原始指标在 `assets/evidence/harvest-box-v0.1.4-settings.json`（生成时间 2026-12-01 21:20 +08）。

| 文件 | 视口宽 | scrollWidth/clientWidth | 页面与结果 |
| --- | ---: | --- | --- |
| `assets/shots/harvest-box-v0.1.4-settings-1280.png` | 1280 | 1280/1280 | 隔离设置初始态：本机用户 / 件，无保存提示 |
| `assets/shots/harvest-box-v0.1.4-settings-saved-1280.png` | 1280 | 1280/1280 | 填罗师傅 / 箱保存后：地址带 `?saved=1`，显示「设置已保存；刷新后仍会保留当前称呼和单位。」 |
| `assets/shots/harvest-box-v0.1.4-settings-refreshed-1280.png` | 1280 | 1280/1280 | 去掉查询串刷新：提示消失，罗师傅 / 箱仍在 |
| `assets/shots/harvest-box-v0.1.4-settings-saved-390.png` | 390 | 390/390 | 手机 390 保存后：提示、称呼和单位单列可见，无横向溢出 |

JSON 记录的检查全部为 true：初始默认值、初始无提示、POST 303 到 `?saved=1`、保存提示可见、保存值正确、刷新无查询串、刷新无提示、刷新值保留、手机保存跳转/提示/称呼。POST 的 303 与刷新逻辑同时由 `tests/test_web.py::test_settings_save_redirect_and_refresh_keep_values` 覆盖。

## v0.1.3 页面证据

本仓 v0.1.3 的 14 张截图由 Playwright 驱动 Microsoft Edge、按真实 CSS 视口截取（`full_page=True`），不是效果图，也不是旧版截图复用。截图脚本 `scripts/capture_ui.py` 可复跑；原始指标在 `assets/evidence/harvest-box-v0.1.3-ui.json`（生成时间 2026-11-30 16:10 +08）。

## 截图清单

| 文件 | 视口宽 | scrollWidth/clientWidth | 页面 |
| --- | ---: | --- | --- |
| `assets/shots/harvest-box-v0.1.3-landing-1280.png` | 1280 | 1280/1280 | 落地页，样例指标与库存票 |
| `assets/shots/harvest-box-v0.1.3-workbench-1280.png` | 1280 | 1280/1280 | 本周装箱台，样例/空白周与最近周 |
| `assets/shots/harvest-box-v0.1.3-session-1280.png` | 1280 | 1280/1280 | 周工作台，8 张箱卡、4 张库存票 |
| `assets/shots/harvest-box-v0.1.3-picking-1280.png` | 1280 | 1280/1280 | 拣货单，总拣货表与逐箱清单 |
| `assets/shots/harvest-box-v0.1.3-session-confirmed-1280.png` | 1280 | 1280/1280 | 确认后的周工作台 |
| `assets/shots/harvest-box-v0.1.3-duplicate-400-1280.png` | 1280 | 1280/1280 | 重复实收批号 400 |
| `assets/shots/harvest-box-v0.1.3-stale-409-1280.png` | 1280 | 1280/1280 | 旧 revision 409 |
| `assets/shots/harvest-box-v0.1.3-session-390.png` | 390 | 390/390 | 干净样例周工作台，手机单列 |
| `assets/shots/harvest-box-v0.1.3-records-390.png` | 390 | 390/390 | 历史周，手机 |
| `assets/shots/harvest-box-v0.1.3-settings-390.png` | 390 | 390/390 | 设置页，手机 |
| `assets/shots/harvest-box-v0.1.3-blank-390.png` | 390 | 390/390 | 空白周，手机 |
| `assets/shots/harvest-box-v0.1.3-session-768.png` | 768 | 768/768 | 平板周工作台 |
| `assets/shots/harvest-box-v0.1.3-session-360.png` | 360 | 360/360 | 360 窄屏周工作台 |
| `assets/shots/harvest-box-v0.1.3-focus-390x520.png` | 390 | 390/390 | 手机键盘高度下表单聚焦 |

14 张全部满足 `scrollWidth <= clientWidth`，即正文无横向溢出。390 / 360 的箱卡为 1 列，主操作按钮实测 48px 高；周工作台和拣货单的表格在 `.mini-table` 内部横滑。

## 已核对的交互

- 工作台点「打开样例周」后落到 `/app/sessions/{id}`；页面显示 `7 箱需要装，1 户暂停，1 箱发生替换，0 箱仍缺菜。`。
- 8 张箱卡中 `substituted` 1 张（郑家，2 kg 胡萝卜 → 白萝卜）、`paused` 1 张（孙家）；4 张库存票；revision 显示 1。
- 拣货单有 4 行总拣货表，郑家替换出现在逐箱清单；打印按钮可见。
- 点击「确认这周可以出库」，填「罗师傅」后跳到确认态，显示 `已由 罗师傅 确认`（本地时间 +08），revision 2；确认后四个补录入口收起，页面显示「本周装箱已锁定」；再用当前 revision 写实收返回 400「已确认」。
- 重复实收批号 `S-261130-CARROT` 在未确认样例提交返回 400，页面显示「实收批号重复」。
- 两个页面同时打开同一未确认样例，第一个提交成功，第二个用 revision 1 提交返回 409，显示「页面已更新（2），请刷新后再提交」。
- 新建空白周显示「空白周」；空白周导出 Markdown 为「本周还没有可装的箱」。
- 手机 390 使用未确认的干净样例：箱卡单列、确认表单和导出按钮可点；历史周列表显示中文状态「空白周 / 已替换 / 已确认」和本地时间；360 无横向溢出。

## 导出证据

- `assets/evidence/harvest-box-v0.1.3-seed-picking.csv`：样例总拣货表。
- `assets/evidence/harvest-box-v0.1.3-seed-boxes.csv`：样例逐箱清单。
- `assets/evidence/harvest-box-v0.1.3-seed-report.md`：样例组合报告。
- `assets/evidence/harvest-box-v0.1.3-confirmed-report.md`：确认后报告，含「罗师傅」与 +08 时间。
- `assets/evidence/harvest-box-v0.1.3-empty-report.md`：空白周报告。

`harvest-box-v0.1.3-ui.json` 保存生成时间、样例 session id、每张截图的 SHA-256、宽高、scroll/client width 和检查结果；`harvest-box-v0.1.3-evidence.zip` 打包截图、JSON、测试报告和导出文件。

## 未覆盖

- 真实农场用户试用、真实客户数据、真实模型连接、弱网和手机物理键盘均未实测。
- 截图中的样例是合成种子；没有把它冒充真实客户或真实农场记录。
- 打印版式已用浏览器打印样式检查，但未连接实体打印机做纸张走纸验证。

## 真实路由截图（D5）

- 截图不是离线模板渲染：同提交启动 uvicorn，SQLite 中创建真实暂停任务，Playwright 访问 `/app/review-tasks/{task_id}`。
- 宽度：1280 / 768 / 390 / 360；证据 JSON 同时记录取消 POST、恢复 POST 与完成态页面检查。

# Harvest Box v0.1.4 发布证据

## 同提交对象

- 代码提交：`93f2e810270ff876ade44d4dd4bad296bf4439ce`（`v0.1.4: settings save refresh evidence and package mypy`）
- 附注 tag：`v0.1.4`，tag object `fd0e7cce877c772883a97799422f962e8aeb426f`，target 为上面的代码提交。
- Release：<https://github.com/wushiyi105-jpg/harvest-box/releases/tag/v0.1.4>，release id `464809823`。

## CI

| 范围 | run | job | 结果 |
| --- | ---: | ---: | --- |
| master 分支 | `46655731273` | `142671539534` | success |
| `v0.1.4` tag | `46655902117` | `142672149668` | success |

两次运行的步骤 6 都是 `Package mypy`，步骤 7 是 `pytest with JUnit`，均 completed/success；tag CI 的 checkout SHA 为 `93f2e810270ff876ade44d4dd4bad296bf4439ce`。

- 分支 CI：<https://github.com/wushiyi105-jpg/harvest-box/actions/runs/46655731273>
- Tag CI：<https://github.com/wushiyi105-jpg/harvest-box/actions/runs/46655902117>

## 本地检查

- `uv run pytest -q --junitxml=...`：23 passed，0 failures，0 errors；JUnit 记录 23 个 testcase。
- `uv run mypy harvest_box`：20 个源文件，0 问题。
- `uv run ruff check .`：All checks passed。
- `uv sync --locked` 和 `uv run alembic upgrade head` 均通过。
- `pyproject.toml`、`uv.lock`、页脚和 CHANGELOG 均为 `0.1.4`。

## UI 证据

4 张 Playwright + Edge 真实视口截图，使用 `HARVEST_BOX_SETTINGS=data/settings-v014-evidence.json` 隔离设置文件，不把测试称呼写成产品默认：

| 文件 | 视口 | scrollWidth/clientWidth | SHA-256 |
| --- | ---: | --- | --- |
| `assets/shots/harvest-box-v0.1.4-settings-1280.png` | 1280 | 1280/1280 | `51ab6c3da5d0813ca8a0c5bcca811397a23fea978bea8b4f9a909853d8d641fb` |
| `assets/shots/harvest-box-v0.1.4-settings-saved-1280.png` | 1280 | 1280/1280 | `4c9efe58daec96712dfa24e4f28b32c0a3444478ce35a4ce2b3d1f531032fd53` |
| `assets/shots/harvest-box-v0.1.4-settings-refreshed-1280.png` | 1280 | 1280/1280 | `64895747cc9e5cd4861facc47b59171120345ebddec9ae897809805e97a872f3` |
| `assets/shots/harvest-box-v0.1.4-settings-saved-390.png` | 390 | 390/390 | `176180c5dd46d753db25700a6206085af6651fa363d027d879ac7cba95410076` |

`assets/evidence/harvest-box-v0.1.4-settings.json` 的 14 项检查全为 true：初始默认值、初始无提示、保存后 303 到 `?saved=1`、保存提示可见、保存值正确、刷新无查询串、刷新无提示、刷新值保留、手机保存跳转/提示/称呼；4 张截图均 `scrollWidth <= clientWidth`。

## Release 资产

- `harvest-box-v0.1.4-evidence.zip`，asset id `817541822`，169,572 bytes，SHA-256 `6cb892d0b9452ff87914af0fac34531453c9e4421c5caa1e792487c01d3261fb`。
- 下载地址：<https://github.com/wushiyi105-jpg/harvest-box/releases/download/v0.1.4/harvest-box-v0.1.4-evidence.zip>
- 下载后复算 SHA-256 与本地一致；包内含 4 张截图、UI JSON、`docs/UI-EVIDENCE.md`、pytest XML/日志、ruff/mypy 日志、README、CHANGELOG、pyproject 和 release-metadata.json。

## 边界

设置页证据是本机隔离设置文件实跑，不是效果图；真实模型连接、真实农场用户试用、弱网、实体手机键盘和实体打印机尚未实测。本版仍是本地单机工具，不含支付、配送路线或多租户。

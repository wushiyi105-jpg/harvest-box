# Harvest Box v0.1.5 发布证据

## 同提交对象

- 代码提交：`208a9787ca82194666310893935352b0da50e984`（`feat: add harvest box v0.1.5 AI review`）
- 文档/证据提交：`2707c47eeeac0e117cbdaa92b8d9358bfcdb9a3f`（`docs: record harvest box v0.1.5 AI evidence`）
- 附注 tag：`v0.1.5`，tag object `65613ca1d7a1dfee179a30adea225f957e4871c7`，target 为 `2707c47eeeac0e117cbdaa92b8d9358bfcdb9a3f`。
- Release：<https://github.com/wushiyi105-jpg/harvest-box/releases/tag/v0.1.5>，release id `465622707`。

## CI

| 范围 | run | job | 结果 |
| --- | ---: | ---: | --- |
| 代码提交 `208a978` | `46773779559` | `143093806744` | success |
| 文档/证据提交 `2707c47` | `46774031977` | `143094694013` | success |
| `v0.1.5` tag（`2707c47`） | `46774199890` | `143095285478` | success |

三次运行均为 `test` job，步骤包含 `uv sync --locked`、`ruff check`、`Package mypy`、`pytest with JUnit`、`Test counts`、`JUnit log`、`alembic upgrade head`，全部 completed/success。tag CI checkout 的 SHA 为 `2707c47eeeac0e117cbdaa92b8d9358bfcdb9a3f`。

- 代码 CI：<https://github.com/wushiyi105-jpg/harvest-box/actions/runs/46773779559>
- 文档 CI：<https://github.com/wushiyi105-jpg/harvest-box/actions/runs/46774031977>
- Tag CI：<https://github.com/wushiyi105-jpg/harvest-box/actions/runs/46774199890>

## 本地检查

- `pytest -q`：27 passed，0 failures，0 errors，0 skipped；JUnit 7.956s，`assets/evidence/harvest-box-v0.1.5-pytest.xml`。
- 覆盖率：`assets/evidence/harvest-box-v0.1.5-coverage.xml`，lines 1,239 / 1,620，line-rate 76.48%。
- `ruff check .`：All checks passed，`assets/evidence/harvest-box-v0.1.5-ruff.txt`。
- `mypy harvest_box`：21 个源文件，0 问题，`assets/evidence/harvest-box-v0.1.5-mypy.txt`。
- `uv lock --check`、`uv sync --locked`：通过。
- `alembic upgrade head`：隔离 DB 通过 `0001 init records`，`assets/evidence/harvest-box-v0.1.5-alembic-upgrade.txt`。
- `pyproject.toml`、`uv.lock`、页面页脚和 CHANGELOG 均为 `0.1.5`。

## UI 证据

6 张同提交 Edge 截图，本地 uvicorn + `scripts/local_openai_stub.py`，测试桩只做固定决策，不是语言模型。截图来自隔离数据库和隔离设置文件，未碰日常设置。

| 文件 | 视口 | 高度 | scrollWidth/clientWidth | SHA-256 |
| --- | ---: | ---: | --- | --- |
| `assets/shots/harvest-box-v0.1.5-review-consent-1280.png` | 1280 | 900 | 1280/1280 | `cdd3135220a8f5d74c28bc2910c8136b33a1fda5bb4579da073f912555ac5a20` |
| `assets/shots/harvest-box-v0.1.5-review-1280.png` | 1280 | 2127 | 1280/1280 | `030fd94ac17f9dbd846e1060d194f77abee4c09d9f0b424bce3be51d91791df3` |
| `assets/shots/harvest-box-v0.1.5-review-saved-1280.png` | 1280 | 2184 | 1280/1280 | `c12799ce04119a2e820517e7eecf857f85f7de152c61b9a6473217b203a5fd7c` |
| `assets/shots/harvest-box-v0.1.5-review-conflict-409-1280.png` | 1280 | 2184 | 1280/1280 | `8b04296b663801099a34d322e99216aa1345bc7bf5ee08328351b9938a6112e9` |
| `assets/shots/harvest-box-v0.1.5-review-recovered-1280.png` | 1280 | 2184 | 1280/1280 | `1f834fc4ab95f20fcd23b9b6a0880595c541bbdb84ce8d249a58254289a9af4a` |
| `assets/shots/harvest-box-v0.1.5-review-390.png` | 390 | 2883 | 390/390 | `16243ca8561632a259bc7ccdc2c3b1f9d12a28bdf6dd16d6fc50362bf04e74f7` |

`assets/evidence/harvest-box-v0.1.5-review-ui.json` 的检查全部为 true，包括高风险判断、判断/解释/工具轨迹、`shortage_basis`、`box_context`、430 字备忘录、待处理提示、4 步工具轨迹、409 状态、输入保留、当前 revision 2、冲突恢复保存、手机待处理提示，以及 Markdown 导出 200、2,201 bytes、SHA-256 `4a3b3072f0810efb50bb533fe1a275b343ece8437d59a11ec43e1ad04b8eab09`。

## 工具分支证据

`assets/evidence/harvest-box-v0.1.5-plan-branches.json`：

- 有替换且仍有缺口：`counts=7/1/2/1`（active/paused/substitution_boxes/unresolved_boxes），工具 `harvest_context → shortage_basis → box_context → finish`，4 步，`stop_reason=finished`，备忘录含「待处理」。
- 齐套：`counts=1/0/0/0`，工具 `harvest_context → finish`，2 步，`stop_reason=finished`，备忘录不含「待处理」。

## Release 资产

- `harvest-box-v0.1.5-evidence.zip`，asset id `819796626`，924,012 bytes，SHA-256 `d1ba3db59e7da56e0a85301e9f8f9f2717d7308e1f0150c870a9b02395782715`。
- `harvest-box-v0.1.5-evidence.zip.sha256`，asset id `819796778`，99 bytes。
- 下载地址：<https://github.com/wushiyi105-jpg/harvest-box/releases/download/v0.1.5/harvest-box-v0.1.5-evidence.zip>
- 下载后复算 SHA-256 与本地一致；ZIP 33 个条目，包含 6 张截图、10 个证据文件、README、CHANGELOG、pyproject、4 份文档、发布说明、release-metadata.json，以及 `review.py`、`test_review.py` 和 5 个提示词快照。

## 边界

- UI 使用本地 OpenAI 兼容测试桩，不是真实语言模型；真实模型 Key、真实供应商备份和真实用户试用未验证。
- 只依据本机周单和领域层分配结果，不验证实际库存、称重、冷链、配送或客户是否接受替换。
- CI 只有 `test` job；本机未运行 Docker，无 GHCR。
- 截图为合成种子，不是农场真实数据。

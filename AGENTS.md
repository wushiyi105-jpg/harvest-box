# AGENTS

本仓遵守 `docs/PRODUCT_STANDARD.md`（《新项目立项与商用交付标准 v1.3》）。

- 业务规则只在 `harvest_box/domain/` 的纯函数；`allocate.py` 的 `build_report()` 是页面、CSV、Markdown 和测试的唯一计算入口。
- Web、CLI、导出共用 `app/service.py`；写操作先 `validate_state()`，再加锁比较 `revision` 后整快照写入。
- 助手只给字段候选，用户确认后走领域校验；不把模型输出直接写正式记录。
- 第三方参考只记思路，不复制代码、历史或整套界面。
- 提交前：`uv run ruff check .`、`uv run pytest`、`uv run alembic upgrade head`。
- 旧 `/app/run`、旧记录和旧导出链接保留兼容；新页面用 `/app/sessions/{id}`。

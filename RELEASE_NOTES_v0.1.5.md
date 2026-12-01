# Harvest Box v0.1.5 — AI 装箱复核

## 这次加了什么

- 新增 AI 装箱复核：先看发送范围，再让模型做判断、解释和备忘录草稿。
- 四个只读工具：`harvest_context`、`shortage_basis`、`box_context`、`finish`；不支持文件路径、SQL、URL 或任意客户查询。
- 风险由领域层设下限：有未处理缺口至少 high，只有替换至少 medium；模型不能把缺口说成全部一致。
- 解释先插入领域层计算的箱数、暂停、替换和缺口，再点名受影响客户，不改写数量。
- 备忘录可编辑、保存和导出 Markdown；保存带 `expected_revision`，旧页面返回 409 并保留输入，可直接再次保存。

## 页面

- `/app/sessions/{id}/review`：发送范围确认
- `/app/reviews/{id}`：判断、解释、工具轨迹、备忘录
- `POST /app/reviews/{id}/memo`：保存备忘录
- `/app/reviews/{id}.md`：导出 Markdown

## 证据

- 6 张同提交 Edge 截图，1280 桌面和 390 手机，均无横向溢出。
- `assets/evidence/harvest-box-v0.1.5-review-ui.json`：UI 检查全部 true，含 409、输入保留、revision 2 和恢复保存。
- `assets/evidence/harvest-box-v0.1.5-plan-branches.json`：有问题样例 4 步、齐套样例 2 步。
- `assets/evidence/harvest-box-v0.1.5-review.md`：导出 Markdown，2,201 bytes。
- 本地 27/27，JUnit 7.956s，覆盖率 76.48%；ruff、mypy 21 源文件、`uv lock --check`、`uv sync --locked` 和 Alembic 均通过。

## 边界

- UI 使用本地 OpenAI 兼容测试桩，不是真实语言模型；真实 Key、真实供应商备份和真实用户试用未验证。
- 只依据本机周单和领域层分配结果，不验证实际库存、称重、冷链、配送或客户接受度。
- CI 只有 `test` job，不调用第三方模型；本机未运行 Docker，无 GHCR。

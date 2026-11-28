"""周箱分配：暂停不占库存，缺菜按箱型缺口列出。"""
from __future__ import annotations

from typing import Any

from ._base import DomainError, finish, list_section, rows, table_section


def run(fields: dict[str, Any]) -> dict[str, Any]:
    customers = rows(str(fields.get("customers", "")), ("name", "box", "paused"), "客户")
    boxes = rows(str(fields.get("boxes", "")), ("box", "veg", "kg"), "箱型")
    stock_rows = rows(str(fields.get("stock", "")), ("veg", "kg"), "实收")
    stock = {r["veg"]: int(r["kg"]) for r in stock_rows}
    need_by_box: dict[str, list[dict[str, str]]] = {}
    for b in boxes:
        need_by_box.setdefault(b["box"], []).append(b)
    plans, missing_total, active = [], 0, 0
    for c in customers:
        if c["paused"].lower() in {"yes", "y", "true", "暂停"}:
            plans.append([c["name"], c["box"], "暂停", "不占库存"])
            continue
        active += 1
        items = need_by_box.get(c["box"])
        if not items:
            raise DomainError(f"未知箱型：{c['box']}")
        got = []
        for item in items:
            want = int(item["kg"])
            have = stock.get(item["veg"], 0)
            take = min(have, want)
            stock[item["veg"]] = have - take
            if take < want:
                missing_total += 1
                got.append(f"{item['veg']}{take}/{want}kg（缺{want - take}）")
            else:
                got.append(f"{item['veg']}{take}kg")
        plans.append([c["name"], c["box"], "正常", "；".join(got)])
    status = "partial" if missing_total else "ok"
    summary = f"{active} 箱需要装，{missing_total} 箱有缺菜。"
    sections = [
        table_section("逐箱清单", ["客户", "箱型", "状态", "内容"], plans),
        list_section("缺菜替换", [f"{p[0]}：{p[3]}" for p in plans if "缺" in p[3]] or ["没有缺菜。"]),
    ]
    return finish(status, f"本周装箱 · {active} 箱", summary,
                  [{"label": "有效箱", "value": str(active)}, {"label": "暂停", "value": str(len(customers) - active)},
                   {"label": "缺菜箱", "value": str(missing_total), "tone": "bad" if missing_total else "good"}],
                  sections, "装箱单.csv", ["customer", "box", "status", "contents"], plans)

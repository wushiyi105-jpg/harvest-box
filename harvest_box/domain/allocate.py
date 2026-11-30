"""周箱分配领域模型：实收、箱型、订单、暂停、偏好与缺货替换。

这个文件只做纯计算，不依赖 Web、数据库或模型。页面、CLI、测试和导出共用同一份结果。
"""
from __future__ import annotations

import copy
import csv
import io
import re
from collections import defaultdict
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from ._base import DomainError, rows

STATUS_LABELS = {
    "ok": "已齐",
    "substituted": "已替换",
    "partial": "有缺菜",
    "empty": "空白周",
    "confirmed": "已确认",
}

BOX_STATUS_LABELS = {
    "complete": "已齐",
    "substituted": "已替换",
    "partial": "待处理",
    "paused": "暂停",
    "preference": "按偏好",
}


def _text(value: Any, label: str) -> str:
    text = str(value or "").strip()
    if not text:
        raise DomainError(f"{label}为空")
    return text


def _optional_text(value: Any) -> str:
    return str(value or "").strip()


def _qty(value: Any, label: str, *, allow_zero: bool = False) -> Decimal:
    text = "" if value is None else str(value).strip()
    if text == "":
        raise DomainError(f"{label}为空")
    try:
        number = Decimal(text)
    except Exception as exc:
        raise DomainError(f"{label}不是数字：{text}") from exc
    if number < 0 or (not allow_zero and number == 0):
        raise DomainError(f"{label}必须大于 0" if not allow_zero else f"{label}不能为负数")
    return number


def _int(value: Any, label: str, *, minimum: int = 1) -> int:
    text = "" if value is None else str(value).strip()
    try:
        number = int(text)
    except ValueError as exc:
        raise DomainError(f"{label}必须是整数：{text}") from exc
    if number < minimum:
        raise DomainError(f"{label}必须大于等于 {minimum}")
    return number


def _date(value: Any, label: str, *, required: bool = True) -> str:
    text = str(value or "").strip()
    if not text:
        if required:
            raise DomainError(f"{label}为空")
        return ""
    try:
        date.fromisoformat(text)
    except ValueError as exc:
        raise DomainError(f"{label}必须是 YYYY-MM-DD：{text}") from exc
    return text


def _kg(value: Any, label: str) -> str:
    unit = _text(value or "kg", f"{label}单位").lower().replace("千克", "kg")
    if unit != "kg":
        raise DomainError(f"{label}目前只支持 kg：{unit}")
    return "kg"


def _bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in {"yes", "y", "true", "1", "on", "暂停", "是"}


def _avoid_list(value: Any) -> list[str]:
    if isinstance(value, list):
        tokens = [str(v).strip() for v in value]
    else:
        tokens = re.split(r"[;；,，、\s]+", str(value or ""))
    out: list[str] = []
    for token in tokens:
        token = token.strip()
        if not token:
            continue
        for prefix in ("不要", "不选", "不吃", "忌", "无"):
            if token.startswith(prefix):
                token = token[len(prefix):].strip()
                break
        if token and token not in out:
            out.append(token)
    return out


def _round(value: Decimal) -> float:
    return float(value.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP))


def fmt_qty(value: Any) -> str:
    """显示用数量：去掉无意义的小数零。"""
    if value is None or value == "":
        return ""
    try:
        number = Decimal(str(value)).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
    except Exception:
        return str(value)
    text = format(number.normalize(), "f")
    return "0" if text == "-0" else text


def empty_state(week_of: str = "") -> dict[str, Any]:
    return {
        "week_of": _date(week_of or date.today().isoformat(), "周起始日期"),
        "box_types": [],
        "stock": [],
        "customers": [],
        "substitutes": [],
        "confirmed_at": "",
        "confirmed_by": "",
    }


def seed_state(week_of: str = "2026-11-30") -> dict[str, Any]:
    """八户、两档箱型、一户暂停、一户不吃香菜和一次临时缺菜。"""
    week = _date(week_of, "周起始日期")
    state = {
        "week_of": week,
        "box_types": [
            {
                "id": "V1",
                "name": "小盒",
                "items": [
                    {"veg": "胡萝卜", "qty": 1, "unit": "kg"},
                    {"veg": "土豆", "qty": 2, "unit": "kg"},
                    {"veg": "香菜", "qty": 0.2, "unit": "kg"},
                ],
            },
            {
                "id": "V2",
                "name": "家庭盒",
                "items": [
                    {"veg": "胡萝卜", "qty": 2, "unit": "kg"},
                    {"veg": "土豆", "qty": 2, "unit": "kg"},
                    {"veg": "香菜", "qty": 0.3, "unit": "kg"},
                ],
            },
        ],
        "stock": [
            {"id": "S-261130-CARROT", "veg": "胡萝卜", "qty": 7, "unit": "kg", "received_on": week, "supplier": "东畦菜地", "note": "当日实收"},
            {"id": "S-261130-POTATO", "veg": "土豆", "qty": 16, "unit": "kg", "received_on": week, "supplier": "东畦菜地", "note": "当日实收"},
            {"id": "S-261130-CILANTRO", "veg": "香菜", "qty": 2, "unit": "kg", "received_on": week, "supplier": "东畦菜地", "note": "当日实收"},
            {"id": "S-261130-RADISH", "veg": "白萝卜", "qty": 2, "unit": "kg", "received_on": week, "supplier": "西棚菜地", "note": "替换备用"},
        ],
        "customers": [
            {"id": "C-01", "name": "陈家", "box": "V1", "paused": False, "avoid": ["香菜"], "note": "不吃香菜"},
            {"id": "C-02", "name": "李家", "box": "V1", "paused": False, "avoid": [], "note": ""},
            {"id": "C-03", "name": "王家", "box": "V1", "paused": False, "avoid": [], "note": ""},
            {"id": "C-04", "name": "赵家", "box": "V1", "paused": False, "avoid": [], "note": ""},
            {"id": "C-05", "name": "周家", "box": "V1", "paused": False, "avoid": [], "note": ""},
            {"id": "C-06", "name": "吴家", "box": "V2", "paused": False, "avoid": [], "note": ""},
            {"id": "C-07", "name": "郑家", "box": "V2", "paused": False, "avoid": [], "note": ""},
            {"id": "C-08", "name": "孙家", "box": "V2", "paused": True, "avoid": [], "note": "本周暂停，不占库存"},
        ],
        "substitutes": [
            {"id": "SUB-01", "from": "胡萝卜", "to": "白萝卜", "priority": 1, "note": "胡萝卜不够时先换白萝卜"},
        ],
        "confirmed_at": "",
        "confirmed_by": "",
    }
    return validate_state(state)


def _ids(items: list[dict[str, Any]], label: str) -> set[str]:
    seen: set[str] = set()
    for item in items:
        item_id = str(item.get("id") or "").strip()
        if not item_id:
            raise DomainError(f"{label}存在空 ID")
        if item_id in seen:
            raise DomainError(f"{label} ID 重复：{item_id}")
        seen.add(item_id)
    return seen


def validate_state(payload: Any) -> dict[str, Any]:
    """校验并整理状态；所有写入口都先经过这里。"""
    if not isinstance(payload, dict):
        raise DomainError("周箱台账格式不正确")
    state = copy.deepcopy(payload)
    for key in ("box_types", "stock", "customers", "substitutes"):
        if not isinstance(state.get(key), list):
            raise DomainError(f"{key} 必须是列表")
    state["week_of"] = _date(state.get("week_of"), "周起始日期")
    state["confirmed_at"] = _optional_text(state.get("confirmed_at"))
    state["confirmed_by"] = _optional_text(state.get("confirmed_by"))
    if state["confirmed_at"] and not state["confirmed_by"]:
        raise DomainError("已确认的周箱缺少确认人")
    if state["confirmed_at"]:
        try:
            datetime.fromisoformat(state["confirmed_at"])
        except ValueError as exc:
            raise DomainError("确认时间格式不正确") from exc

    box_ids = _ids(state["box_types"], "箱型")
    for box in state["box_types"]:
        box["name"] = _text(box.get("name") or box["id"], f"箱型 {box['id']} 的名称")
        items = box.get("items")
        if not isinstance(items, list) or not items:
            raise DomainError(f"箱型 {box['id']} 没有装菜项")
        seen_veg: set[str] = set()
        for item in items:
            if not isinstance(item, dict):
                raise DomainError(f"箱型 {box['id']} 的装菜项格式不正确")
            item["veg"] = _text(item.get("veg"), f"箱型 {box['id']} 的蔬菜名")
            if item["veg"] in seen_veg:
                raise DomainError(f"箱型 {box['id']} 的 {item['veg']} 重复")
            seen_veg.add(item["veg"])
            item["qty"] = _round(_qty(item.get("qty"), f"箱型 {box['id']} 的 {item['veg']} 数量"))
            item["unit"] = _kg(item.get("unit"), f"箱型 {box['id']} 的 {item['veg']}")

    _ids(state["stock"], "实收批")
    for lot in state["stock"]:
        lot["veg"] = _text(lot.get("veg"), f"实收 {lot['id']} 的蔬菜名")
        lot["qty"] = _round(_qty(lot.get("qty"), f"实收 {lot['id']} 的 {lot['veg']} 数量"))
        lot["unit"] = _kg(lot.get("unit"), f"实收 {lot['id']} 的 {lot['veg']}")
        lot["received_on"] = _date(lot.get("received_on"), f"实收 {lot['id']} 的日期")
        lot["supplier"] = _optional_text(lot.get("supplier"))
        lot["note"] = _optional_text(lot.get("note"))

    _ids(state["customers"], "订单")
    for customer in state["customers"]:
        customer["name"] = _text(customer.get("name"), f"订单 {customer['id']} 的客户名")
        customer["box"] = _text(customer.get("box"), f"订单 {customer['id']} 的箱型")
        if customer["box"] not in box_ids:
            raise DomainError(f"订单 {customer['id']} 指向未知箱型：{customer['box']}")
        customer["paused"] = _bool(customer.get("paused"))
        customer["avoid"] = _avoid_list(customer.get("avoid"))
        customer["note"] = _optional_text(customer.get("note"))

    _ids(state["substitutes"], "替换规则")
    for rule in state["substitutes"]:
        rule["from"] = _text(rule.get("from"), f"替换规则 {rule['id']} 的原菜")
        rule["to"] = _text(rule.get("to"), f"替换规则 {rule['id']} 的替代菜")
        if rule["from"] == rule["to"]:
            raise DomainError(f"替换规则 {rule['id']} 不能自己替换自己")
        rule["priority"] = _int(rule.get("priority", 1), f"替换规则 {rule['id']} 的优先级")
        rule["note"] = _optional_text(rule.get("note"))

    # 没有订单时允许空箱型，方便先建周再登记；有订单时全部箱型必须可解析。
    if state["customers"] and not state["box_types"]:
        raise DomainError("有订单但没有箱型配置")
    return state


def _normalize_block(state: dict[str, Any], fields: dict[str, Any]) -> dict[str, Any]:
    key = "customers"
    customer = {
        "id": _optional_text(fields.get("customer_id")),
        "name": _text(fields.get("name"), "客户名"),
        "box": _text(fields.get("box"), "箱型"),
        "paused": _bool(fields.get("paused")),
        "avoid": _avoid_list(fields.get("avoid")),
        "note": _optional_text(fields.get("note")),
    }
    if not customer["id"]:
        index = len(state[key]) + 1
        while f"C-{index:02d}" in {c["id"] for c in state[key]}:
            index += 1
        customer["id"] = f"C-{index:02d}"
    return customer


def add_stock(state: dict[str, Any], fields: dict[str, Any]) -> dict[str, Any]:
    next_state = copy.deepcopy(validate_state(state))
    stock_id = _text(fields.get("stock_id"), "实收批号")
    if stock_id in {lot["id"] for lot in next_state["stock"]}:
        raise DomainError(f"实收批号重复：{stock_id}")
    next_state["stock"].append({
        "id": stock_id,
        "veg": _text(fields.get("veg"), "蔬菜名"),
        "qty": _qty(fields.get("qty"), "实收数量"),
        "unit": _kg(fields.get("unit"), "实收数量"),
        "received_on": _date(fields.get("received_on") or next_state["week_of"], "实收日期"),
        "supplier": _optional_text(fields.get("supplier")),
        "note": _optional_text(fields.get("note")),
    })
    return validate_state(next_state)


def add_customer(state: dict[str, Any], fields: dict[str, Any]) -> dict[str, Any]:
    next_state = copy.deepcopy(validate_state(state))
    customer = _normalize_block(next_state, fields)
    next_state["customers"].append(customer)
    return validate_state(next_state)


def add_substitute(state: dict[str, Any], fields: dict[str, Any]) -> dict[str, Any]:
    next_state = copy.deepcopy(validate_state(state))
    rule_id = _optional_text(fields.get("rule_id"))
    if not rule_id:
        index = len(next_state["substitutes"]) + 1
        while f"SUB-{index:02d}" in {r["id"] for r in next_state["substitutes"]}:
            index += 1
        rule_id = f"SUB-{index:02d}"
    if rule_id in {r["id"] for r in next_state["substitutes"]}:
        raise DomainError(f"替换规则 ID 重复：{rule_id}")
    next_state["substitutes"].append({
        "id": rule_id,
        "from": _text(fields.get("from"), "原菜"),
        "to": _text(fields.get("to"), "替代菜"),
        "priority": _int(fields.get("priority", 1), "优先级"),
        "note": _optional_text(fields.get("note")),
    })
    return validate_state(next_state)


def add_box_item(state: dict[str, Any], fields: dict[str, Any]) -> dict[str, Any]:
    next_state = copy.deepcopy(validate_state(state))
    box_id = _text(fields.get("box"), "箱型代码")
    name = _optional_text(fields.get("box_name")) or box_id
    veg = _text(fields.get("veg"), "蔬菜名")
    qty = _qty(fields.get("qty"), "装菜数量")
    unit = _kg(fields.get("unit"), "装菜数量")
    boxes = {box["id"]: box for box in next_state["box_types"]}
    box = boxes.get(box_id)
    if box is None:
        next_state["box_types"].append({"id": box_id, "name": name, "items": [{"veg": veg, "qty": qty, "unit": unit}]})
    else:
        if name != box["name"] and _optional_text(fields.get("box_name")):
            box["name"] = name
        item = next((item for item in box["items"] if item["veg"] == veg), None)
        if item is None:
            box["items"].append({"veg": veg, "qty": qty, "unit": unit})
        else:
            item["qty"] = qty
            item["unit"] = unit
    return validate_state(next_state)


def state_from_csv(fields: dict[str, Any], week_of: str = "") -> dict[str, Any]:
    """把旧版三个 CSV 文本导入新工作台；字段与 AI 草稿保持一致。"""
    week = _date(week_of or date.today().isoformat(), "周起始日期")
    state = empty_state(week)
    box_rows = rows(str(fields.get("boxes", "")), ("box", "veg", "kg"), "箱型")
    stock_rows = rows(str(fields.get("stock", "")), ("veg", "kg"), "实收")
    customer_rows = rows(str(fields.get("customers", "")), ("name", "box", "paused"), "客户")
    box_map: dict[str, dict[str, Any]] = {}
    for row in box_rows:
        box_id = _text(row.get("box"), "箱型代码")
        box = box_map.setdefault(box_id, {"id": box_id, "name": box_id, "items": []})
        box["items"].append({"veg": _text(row.get("veg"), "蔬菜名"), "qty": row.get("kg"), "unit": "kg"})
    state["box_types"] = list(box_map.values())
    state["stock"] = []
    for index, row in enumerate(stock_rows, start=1):
        state["stock"].append({
            "id": f"S-{index:02d}",
            "veg": _text(row.get("veg"), "蔬菜名"),
            "qty": row.get("kg"),
            "unit": "kg",
            "received_on": _date(row.get("received_on") or week, "实收日期"),
            "supplier": _optional_text(row.get("supplier")),
            "note": "",
        })
    state["customers"] = []
    for index, row in enumerate(customer_rows, start=1):
        state["customers"].append({
            "id": f"C-{index:02d}",
            "name": _text(row.get("name"), "客户名"),
            "box": _text(row.get("box"), "箱型"),
            "paused": _bool(row.get("paused")),
            "avoid": _avoid_list(row.get("avoid")),
            "note": _optional_text(row.get("note")),
        })
    return validate_state(state)


def _box_status(lines: list[dict[str, Any]], paused: bool) -> str:
    if paused:
        return "paused"
    if any(int(line["short_qty"] * 1000) > 0 for line in lines):
        return "partial"
    if any(int(line["replacement_qty"] * 1000) > 0 for line in lines):
        return "substituted"
    if any(line["line_status"] == "preference" for line in lines):
        return "preference"
    return "complete"


def build_report(state: dict[str, Any]) -> dict[str, Any]:
    """按订单顺序分配；暂停不占库存；缺菜先走替换规则。"""
    state = validate_state(state)
    week = date.fromisoformat(state["week_of"])
    iso = week.isocalendar()
    week_label = f"{iso.year}-W{iso.week:02d}"
    stock_initial: defaultdict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    stock: defaultdict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    for lot in state["stock"]:
        qty = Decimal(str(lot["qty"]))
        stock_initial[lot["veg"]] += qty
        stock[lot["veg"]] += qty

    required: defaultdict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    allocated: defaultdict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    replacement_in: defaultdict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    replacement_out: defaultdict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    boxes_by_id = {box["id"]: box for box in state["box_types"]}
    rules = sorted(state["substitutes"], key=lambda rule: (int(rule["priority"]), rule["id"]))
    lines_by_customer: list[dict[str, Any]] = []
    substitutions: list[dict[str, Any]] = []
    unresolved: list[dict[str, Any]] = []
    active = 0
    paused = 0
    preference_skips = 0

    for customer in state["customers"]:
        if customer["paused"]:
            paused += 1
            lines_by_customer.append({
                "customer": customer, "box": "", "lines": [], "status": "paused",
                "status_label": BOX_STATUS_LABELS["paused"], "substitutions": 0, "short": 0,
                "note": customer["note"] or "暂停，不占库存",
            })
            continue
        active += 1
        box = boxes_by_id[customer["box"]]
        lines: list[dict[str, Any]] = []
        box_had_substitution = 0
        box_short = Decimal("0")
        for item in box["items"]:
            veg = item["veg"]
            need = Decimal(str(item["qty"]))
            if veg in customer["avoid"]:
                preference_skips += 1
                lines.append({
                    "veg": veg, "need": _round(need), "unit": item["unit"],
                    "allocated": 0.0, "short_qty": 0.0, "replacement_to": "",
                    "replacement_qty": 0.0, "line_status": "preference",
                    "note": f"按 {customer['name']} 的偏好不加 {veg}",
                })
                continue
            required[veg] += need
            have = stock[veg]
            take = min(have, need)
            stock[veg] -= take
            allocated[veg] += take
            short = need - take
            replacement_lines: list[dict[str, Any]] = []
            if short > 0:
                for rule in rules:
                    if rule["from"] != veg or rule["to"] in customer["avoid"]:
                        continue
                    target = rule["to"]
                    target_have = stock[target]
                    if target_have <= 0:
                        continue
                    take_sub = min(target_have, short)
                    if take_sub <= 0:
                        continue
                    stock[target] -= take_sub
                    replacement_in[target] += take_sub
                    replacement_out[veg] += take_sub
                    short -= take_sub
                    replacement_lines.append({
                        "customer": customer["id"], "customer_name": customer["name"],
                        "box": customer["box"], "from": veg, "to": target,
                        "qty": _round(take_sub), "unit": item["unit"], "rule": rule["id"],
                    })
                    substitutions.append(replacement_lines[-1])
                    box_had_substitution += 1
                    if short <= 0:
                        break
            if short > 0:
                box_short += short
                unresolved.append({
                    "customer": customer["id"], "customer_name": customer["name"],
                    "box": customer["box"], "veg": veg, "short": _round(short), "unit": item["unit"],
                    "reason": "没有可用库存或替换菜",
                })
            line_status = "substituted" if replacement_lines and short <= 0 else ("short" if short > 0 else "full")
            lines.append({
                "veg": veg, "need": _round(need), "unit": item["unit"],
                "allocated": _round(take), "short_qty": _round(short),
                "replacement_to": "+".join(line["to"] for line in replacement_lines),
                "replacement_qty": _round(sum((Decimal(str(line["qty"])) for line in replacement_lines), Decimal("0"))),
                "line_status": line_status,
                "note": ("；".join(f"{line['to']} {fmt_qty(line['qty'])}{line['unit']}" for line in replacement_lines)
                         if replacement_lines else ""),
            })
        status = _box_status(lines, False)
        lines_by_customer.append({
            "customer": customer, "box": box["id"], "box_name": box["name"], "lines": lines,
            "status": status, "status_label": BOX_STATUS_LABELS[status],
            "substitutions": box_had_substitution, "short": _round(box_short),
            "note": customer["note"],
        })

    picking: list[dict[str, Any]] = []
    veg_order: list[str] = []
    for box in state["box_types"]:
        for item in box["items"]:
            if item["veg"] not in veg_order:
                veg_order.append(item["veg"])
    for lot in state["stock"]:
        if lot["veg"] not in veg_order:
            veg_order.append(lot["veg"])
    for rule in rules:
        for veg in (rule["from"], rule["to"]):
            if veg not in veg_order:
                veg_order.append(veg)
    for veg in [name for name in veg_order if name in (set(stock_initial) | set(required) | set(allocated) | set(replacement_in))]:
        received = stock_initial[veg]
        pick = required[veg]
        pick_allocated = allocated[veg]
        pick_short = max(Decimal("0"), pick - pick_allocated - replacement_out[veg])
        picking.append({
            "veg": veg, "unit": "kg", "received": _round(received), "required": _round(pick),
            "allocated": _round(pick_allocated), "replacement_in": _round(replacement_in[veg]),
            "replacement_out": _round(replacement_out[veg]), "short": _round(pick_short),
            "remaining": _round(received - pick_allocated - replacement_in[veg]),
        })

    unresolved_count = len({item["customer"] for item in unresolved})
    substitution_boxes = len({item["customer"] for item in substitutions})
    if not state["customers"]:
        status = "empty"
    elif unresolved_count:
        status = "partial"
    elif state["confirmed_at"]:
        status = "confirmed"
    elif substitutions:
        status = "substituted"
    else:
        status = "ok"
    status_label = "已确认" if state["confirmed_at"] else STATUS_LABELS[status]
    summary = (
        "本周还没有可装的箱；先登记订单与实收。" if status == "empty"
        else f"{active} 箱需要装，{paused} 户暂停，{substitution_boxes} 箱发生替换，{unresolved_count} 箱仍缺菜。"
    )
    if status == "confirmed":
        summary = f"本周装箱已确认：{active} 箱，{substitution_boxes} 箱发生替换，{unresolved_count} 箱待处理。"
    metrics = [
        {"label": "有效箱", "value": str(active), "tone": "good" if active else ""},
        {"label": "暂停", "value": str(paused), "tone": ""},
        {"label": "发生替换", "value": str(substitution_boxes), "tone": "warn" if substitution_boxes else ""},
        {"label": "待处理", "value": str(unresolved_count), "tone": "bad" if unresolved_count else "good"},
    ]
    return {
        "status": status,
        "status_label": status_label,
        "title": f"第 {week_label} 周装箱",
        "summary": summary,
        "metrics": metrics,
        "week_of": state["week_of"],
        "week_label": week_label,
        "active_count": active,
        "paused_count": paused,
        "substitution_count": substitution_boxes,
        "unresolved_count": unresolved_count,
        "preference_skips": preference_skips,
        "boxes": lines_by_customer,
        "stock_rows": picking,
        "picking": picking,
        "substitutions": substitutions,
        "unresolved": unresolved,
        "confirmed_at": state["confirmed_at"],
        "confirmed_by": state["confirmed_by"],
    }


def confirm_state(state: dict[str, Any], actor: str, at: str) -> dict[str, Any]:
    report = build_report(state)
    if report["status"] == "empty":
        raise DomainError("本周没有有效箱，不能确认装箱")
    if report["unresolved_count"]:
        raise DomainError(f"还有 {report['unresolved_count']} 箱缺菜未处理，先补替换或调整库存")
    actor = _text(actor, "确认人")
    try:
        datetime.fromisoformat(at)
    except ValueError as exc:
        raise DomainError("确认时间格式不正确") from exc
    next_state = copy.deepcopy(validate_state(state))
    next_state["confirmed_at"] = at
    next_state["confirmed_by"] = actor
    return validate_state(next_state)


def export_picking_csv(report: dict[str, Any]) -> str:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["veg", "received_kg", "required_kg", "allocated_kg", "replacement_in_kg", "short_kg", "remaining_kg"])
    for row in report["picking"]:
        writer.writerow([row["veg"], fmt_qty(row["received"]), fmt_qty(row["required"]), fmt_qty(row["allocated"]),
                         fmt_qty(row["replacement_in"]), fmt_qty(row["short"]), fmt_qty(row["remaining"])])
    return out.getvalue()


def export_boxes_csv(report: dict[str, Any]) -> str:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["customer_id", "customer", "box", "box_name", "status", "veg", "need_kg",
                     "allocated_kg", "replacement_to", "replacement_kg", "short_kg", "note"])
    for box in report["boxes"]:
        if box["status"] == "paused":
            writer.writerow([box["customer"]["id"], box["customer"]["name"], box["customer"]["box"],
                             "", "暂停", "", "", "", "", "", "", box["note"]])
            continue
        for line in box["lines"]:
            writer.writerow([box["customer"]["id"], box["customer"]["name"], box["box"], box["box_name"],
                             box["status_label"], line["veg"], fmt_qty(line["need"]), fmt_qty(line["allocated"]),
                             line["replacement_to"], fmt_qty(line["replacement_qty"]), fmt_qty(line["short_qty"]),
                             line["note"]])
    return out.getvalue()


def export_markdown(report: dict[str, Any]) -> str:
    lines = [f"# {report['title']}", "", report["summary"], ""]
    for metric in report["metrics"]:
        lines.append(f"- **{metric['label']}**：{metric['value']}")
    lines += ["", "## 总拣货表", "",
              "| 蔬菜 | 实收 kg | 需求 kg | 已分 kg | 替换入 kg | 缺口 kg | 余量 kg |",
              "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for row in report["picking"]:
        lines.append("| " + " | ".join([row["veg"], fmt_qty(row["received"]), fmt_qty(row["required"]),
                                          fmt_qty(row["allocated"]), fmt_qty(row["replacement_in"]),
                                          fmt_qty(row["short"]), fmt_qty(row["remaining"])]) + " |")
    lines += ["", "## 逐箱清单", "",
              "| 客户 | 箱型 | 状态 | 蔬菜 | 需求 kg | 已分 kg | 替换 | 缺口 kg |",
              "| --- | --- | --- | --- | ---: | ---: | --- | ---: |"]
    for box in report["boxes"]:
        if box["status"] == "paused":
            lines.append(f"| {box['customer']['name']} | {box['customer']['box']} | 暂停 | — | — | — | — | — |")
            continue
        for line in box["lines"]:
            replacement = f"{line['replacement_to']} {fmt_qty(line['replacement_qty'])}" if line["replacement_to"] else "—"
            lines.append(f"| {box['customer']['name']} | {box['box']} | {box['status_label']} | {line['veg']} | "
                         f"{fmt_qty(line['need'])} | {fmt_qty(line['allocated'])} | {replacement} | {fmt_qty(line['short_qty'])} |")
    lines += ["", "## 替换与待处理", ""]
    if report["substitutions"]:
        for item in report["substitutions"]:
            lines.append(f"- {item['customer_name']}：{item['from']} 缺 {fmt_qty(item['qty'])} kg，换 {item['to']} {fmt_qty(item['qty'])} kg")
    else:
        lines.append("- 没有发生替换。")
    if report["unresolved"]:
        for item in report["unresolved"]:
            lines.append(f"- 待处理：{item['customer_name']} 的 {item['veg']} 缺 {fmt_qty(item['short'])} kg")
    else:
        lines.append("- 没有未处理缺口。")
    if report["confirmed_at"]:
        lines += ["", "## 确认", f"- 确认人：{report['confirmed_by']}", f"- 确认时间：{report['confirmed_at']}"]
    return "\n".join(lines) + "\n"


__all__ = [
    "DomainError", "empty_state", "seed_state", "validate_state", "build_report", "state_from_csv",
    "add_stock", "add_customer", "add_substitute", "add_box_item", "confirm_state",
    "export_picking_csv", "export_boxes_csv", "export_markdown", "fmt_qty",
]

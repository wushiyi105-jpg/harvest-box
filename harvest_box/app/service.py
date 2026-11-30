"""应用用例：建立周箱工作台、写实收/订单/替换、确认并生成拣货单。"""
from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import uuid4

from harvest_box.domain.allocate import (
    DomainError,
    add_box_item,
    add_customer,
    add_stock,
    add_substitute,
    build_report,
    confirm_state,
    empty_state,
    seed_state,
    state_from_csv,
    validate_state,
)
from harvest_box.domain.reconcile import run as legacy_run


def _now() -> str:
    return datetime.now().astimezone().isoformat()


def _state_from_record(record: dict[str, Any]) -> dict[str, Any]:
    fields = record.get("fields") or {}
    return validate_state(fields.get("state") or empty_state())


def make_session(state: dict[str, Any], record_id: str = "") -> dict[str, Any]:
    state = validate_state(state)
    result = build_report(state)
    return {
        "id": record_id or uuid4().hex[:12],
        "kind": "harvest-box-session",
        "status": result["status"],
        "created_at": _now(),
        "fields": {"state": state, "revision": 1},
        "result": result,
        "summary": result["summary"],
    }


def create_session(state: dict[str, Any] | None = None, week_of: str = "", record_id: str = "") -> dict[str, Any]:
    state = state if state is not None else seed_state(week_of or "2026-11-30")
    return make_session(state, record_id)


def create_week(mode: str, week_of: str = "", record_id: str = "") -> dict[str, Any]:
    if mode == "sample":
        return make_session(seed_state(week_of or "2026-11-30"), record_id)
    if mode == "blank":
        return make_session(empty_state(week_of), record_id)
    raise DomainError(f"未知建档方式：{mode}")


def create_from_csv(fields: dict[str, Any], week_of: str = "", record_id: str = "") -> dict[str, Any]:
    return make_session(state_from_csv(fields, week_of), record_id)


def state_for(record: dict[str, Any]) -> dict[str, Any]:
    return _state_from_record(record)


def result_for(state: dict[str, Any]) -> dict[str, Any]:
    return build_report(validate_state(state))


def apply_action(state: dict[str, Any], action: str, fields: dict[str, Any], actor: str = "") -> dict[str, Any]:
    if action != "confirm" and state.get("confirmed_at"):
        raise DomainError("本周装箱已确认；如需修改，请新建一张周单")
    if action == "stock":
        return add_stock(state, fields)
    if action == "customer":
        return add_customer(state, fields)
    if action == "substitute":
        return add_substitute(state, fields)
    if action == "box":
        return add_box_item(state, fields)
    if action == "confirm":
        if state.get("confirmed_at"):
            raise DomainError("本周装箱已经确认，不能重复确认")
        return confirm_state(state, actor or fields.get("confirmed_by") or "本机配菜员", _now())
    raise DomainError(f"未知写入动作：{action}")


def execute(fields: dict[str, Any]) -> dict[str, Any]:
    """v0.1.1 的 CSV 入口；保留兼容页面和旧客户端。"""
    result = legacy_run(fields)
    return {
        "id": uuid4().hex[:12],
        "kind": "harvest-box",
        "status": result.get("status", "ok"),
        "created_at": _now(),
        "fields": fields,
        "result": result,
        "summary": result.get("summary", ""),
    }


def legacy_result(record: dict[str, Any]) -> dict[str, Any]:
    return record.get("result") or {}


__all__ = [
    "execute", "legacy_result", "create_session", "create_week", "create_from_csv",
    "state_for", "result_for", "apply_action", "make_session", "DomainError",
]

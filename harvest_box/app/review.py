"""AI 装箱复核：判断、解释、装箱处置备忘录，以及读取工具结果的有限规划。

模型只读应用层整理过的周单摘要、箱单行、替换和缺口。数量、箱数和状态由领域层
计算；工具不接受任意文件路径、SQL、网络地址或未登记动作。
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Callable, Literal

from pydantic import BaseModel, Field, ValidationError

from harvest_box.domain.allocate import build_report, fmt_qty, validate_state
from harvest_box.ports.model_client import ModelClient, ModelError

MAX_STEPS = 5
MAX_TEXT = 6000
LIMITS = "只依据本机周单和领域层分配结果，不验证实际库存、供应商称重、冷链、配送或客户是否接受替换。"
ALLOWED_TOOLS = {
    "harvest_context": "读取本周装箱状态、有效/暂停/替换/待处理数量、指标和摘要；无参数。",
    "box_context": "读取一箱的客户、箱型、状态和逐行分配；参数只能是本周箱单里的 customer_id。",
    "shortage_basis": "读取未处理缺口、替换记录和库存缺口，并按领域层结果给出处置依据；无参数。",
    "finish": "资料足够时结束规划；无参数。",
}


class ReviewError(ValueError):
    """用户可读的复核失败；页面保留原周单并给重试入口。"""


class Citation(BaseModel):
    source: str = Field(default="", max_length=120)
    label: str = Field(default="", max_length=160)
    value: str = Field(default="", max_length=240)


class Judgment(BaseModel):
    severity: Literal["none", "low", "medium", "high"]
    categories: list[str] = Field(default_factory=list, max_length=8)
    rationale: str = Field(min_length=1, max_length=2000)
    citations: list[Citation] = Field(default_factory=list, max_length=12)
    uncertainties: list[str] = Field(default_factory=list, max_length=8)


class Explanation(BaseModel):
    summary: str = Field(min_length=1, max_length=2000)
    points: list[str] = Field(default_factory=list, max_length=8)
    citations: list[Citation] = Field(default_factory=list, max_length=12)
    uncertainty: str = Field(default="", max_length=600)


class Memo(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    body: str = Field(min_length=1, max_length=MAX_TEXT)
    citations: list[Citation] = Field(default_factory=list, max_length=12)


class PlanDecision(BaseModel):
    action: str = Field(min_length=1, max_length=40)
    args: dict[str, Any] = Field(default_factory=dict)
    reason: str = Field(default="", max_length=600)


def _text(value: Any, limit: int = 240) -> str:
    return str(value if value is not None else "")[:limit]


def _num(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _box_rows(report: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for box in report.get("boxes", []):
        customer = box.get("customer") or {}
        if box.get("status") == "paused":
            rows.append(
                {
                    "customer_id": _text(customer.get("id"), 40),
                    "name": _text(customer.get("name"), 80),
                    "box": "",
                    "status": "paused",
                    "status_label": "暂停",
                    "short": 0.0,
                    "substitutions": 0,
                    "preference": [],
                    "lines": [],
                }
            )
            continue
        rows.append(
            {
                "customer_id": _text(customer.get("id"), 40),
                "name": _text(customer.get("name"), 80),
                "box": _text(box.get("box"), 40),
                "status": _text(box.get("status"), 20),
                "status_label": _text(box.get("status_label"), 40),
                "short": _num(box.get("short")),
                "substitutions": int(box.get("substitutions") or 0),
                "preference": [str(item)[:30] for item in (customer.get("avoid") or [])],
                "lines": [
                    {
                        "veg": _text(line.get("veg"), 40),
                        "need": _num(line.get("need")),
                        "allocated": _num(line.get("allocated")),
                        "short": _num(line.get("short_qty")),
                        "replacement_to": _text(line.get("replacement_to"), 80),
                        "replacement_qty": _num(line.get("replacement_qty")),
                        "status": _text(line.get("line_status"), 20),
                        "note": _text(line.get("note"), 240),
                    }
                    for line in box.get("lines", [])
                ],
            }
        )
    return rows


def build_context(record: dict[str, Any]) -> dict[str, Any]:
    """只发送复核所需的周单字段；联系方式、Key、设置和原始表单不进模型。"""
    fields = record.get("fields") or {}
    state = validate_state(fields.get("state") or {})
    report = build_report(state)
    boxes = _box_rows(report)
    counts = {
        "active": int(report.get("active_count") or 0),
        "paused": int(report.get("paused_count") or 0),
        "substitution_boxes": int(report.get("substitution_count") or 0),
        "unresolved_boxes": int(report.get("unresolved_count") or 0),
        "substitution_events": len(report.get("substitutions") or []),
        "preference_skips": int(report.get("preference_skips") or 0),
    }
    stock = [
        {
            "veg": _text(row.get("veg"), 40),
            "received": _num(row.get("received")),
            "required": _num(row.get("required")),
            "allocated": _num(row.get("allocated")),
            "replacement_in": _num(row.get("replacement_in")),
            "replacement_out": _num(row.get("replacement_out")),
            "short": _num(row.get("short")),
            "remaining": _num(row.get("remaining")),
        }
        for row in report.get("picking", [])
    ]
    substitutions = [
        {
            "customer_id": _text(item.get("customer"), 40),
            "customer_name": _text(item.get("customer_name"), 80),
            "box": _text(item.get("box"), 40),
            "from": _text(item.get("from"), 40),
            "to": _text(item.get("to"), 40),
            "qty": _num(item.get("qty")),
            "unit": _text(item.get("unit"), 20),
            "rule": _text(item.get("rule"), 40),
        }
        for item in report.get("substitutions", [])
    ]
    unresolved = [
        {
            "customer_id": _text(item.get("customer"), 40),
            "customer_name": _text(item.get("customer_name"), 80),
            "box": _text(item.get("box"), 40),
            "veg": _text(item.get("veg"), 40),
            "short": _num(item.get("short")),
            "unit": _text(item.get("unit"), 20),
            "reason": _text(item.get("reason"), 240),
        }
        for item in report.get("unresolved", [])
    ]
    metrics = [
        {
            "label": _text(item.get("label"), 40),
            "value": _text(item.get("value"), 80),
            "tone": _text(item.get("tone"), 20),
        }
        for item in report.get("metrics", [])
    ]
    return {
        "record_id": _text(record.get("id"), 40),
        "title": _text(report.get("title", "本周装箱"), 160),
        "week_of": _text(report.get("week_of"), 40),
        "week_label": _text(report.get("week_label"), 40),
        "status": _text(report.get("status"), 20),
        "status_label": _text(report.get("status_label"), 40),
        "summary": _text(report.get("summary"), 2000),
        "confirmed_at": _text(report.get("confirmed_at"), 80),
        "confirmed_by": _text(report.get("confirmed_by"), 80),
        "source": {
            "week_of": _text(report.get("week_of"), 40),
            "week_label": _text(report.get("week_label"), 40),
            "record_id": _text(record.get("id"), 40),
            "revision": int(fields.get("revision", 1) or 1),
        },
        "boxes": boxes,
        "substitutions": substitutions,
        "unresolved": unresolved,
        "stock": stock,
        "metrics": metrics,
        "counts": counts,
        "allowed_tools": ALLOWED_TOOLS,
        "limits": LIMITS,
    }


def _tool_harvest_context(context: dict[str, Any]) -> dict[str, Any]:
    counts = context["counts"]
    return {
        "title": context["title"],
        "week_of": context["week_of"],
        "week_label": context["week_label"],
        "status": context["status"],
        "status_label": context["status_label"],
        "summary": context["summary"],
        "metrics": context["metrics"],
        "counts": counts,
        "confirmed": bool(context["confirmed_at"]),
        "quick_summary": (
            f"{counts['active']} 箱需要装，{counts['paused']} 户暂停，"
            f"{counts['substitution_boxes']} 箱发生替换，{counts['unresolved_boxes']} 箱仍缺菜。"
        ),
    }


def _tool_box_context(context: dict[str, Any], args: dict[str, Any]) -> dict[str, Any]:
    if set(args) - {"customer_id"}:
        raise ReviewError("box_context 只接受 customer_id 参数")
    customer_id = _text(args.get("customer_id"), 40).strip()
    if not customer_id:
        raise ReviewError("box_context 需要本周箱单里的 customer_id")
    box = next((row for row in context["boxes"] if row["customer_id"] == customer_id), None)
    if box is None:
        raise ReviewError("客户不在本周箱单中，不能读取任意记录")
    if box["status"] == "paused":
        summary = f"{box['name']}：本周暂停，不占库存"
    elif box["short"] > 0:
        summary = f"{box['name']}：{box['status_label']}，仍缺 {fmt_qty(box['short'])} kg"
    elif box["substitutions"]:
        summary = f"{box['name']}：{box['status_label']}，发生 {box['substitutions']} 次替换"
    else:
        summary = f"{box['name']}：{box['status_label']}"
    return {
        **box,
        "summary": summary,
        "meaning": "这是本周箱单中的一箱；数量来自领域层分配，不是模型估算。",
    }


def _tool_shortage_basis(context: dict[str, Any]) -> dict[str, Any]:
    unresolved = context["unresolved"]
    substitutions = context["substitutions"]
    gaps = [row for row in context["stock"] if row["short"] > 0]
    names = sorted({item["customer_name"] for item in unresolved})
    actions: list[str] = []
    if unresolved:
        actions.append("先补足缺口或增加可用替换规则，再确认本周装箱。")
    if substitutions:
        actions.append("逐箱核对替换菜名和数量，并在出库前告知客户。")
    if context["counts"]["paused"]:
        actions.append("暂停户不占库存；确认时不要把他们算进有效箱。")
    if not unresolved and not substitutions:
        actions.append("没有未处理缺口或替换；仍建议核对实际称重和交付地址后再确认。")
    return {
        "unresolved": unresolved,
        "substitutions": substitutions,
        "stock_gaps": gaps,
        "affected_customers": names,
        "safe_to_confirm": not unresolved and not bool(context["confirmed_at"]),
        "actions": actions,
        "limits": LIMITS,
        "summary": (
            f"{len(unresolved)} 箱仍缺菜，{len(substitutions)} 次替换；不能直接确认。"
            if unresolved
            else f"没有未处理缺口；{len(substitutions)} 次替换需要逐箱核对。"
        ),
    }


def execute_tool(name: str, args: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    if name not in ALLOWED_TOOLS:
        raise ReviewError(f"未登记的工具：{name}")
    if not isinstance(args, dict):
        raise ReviewError("工具参数必须是对象")
    if name == "finish":
        return {"summary": "规划结束", "finished": True}
    if name != "box_context" and args:
        raise ReviewError(f"{name} 不接受参数")
    if name == "harvest_context":
        return _tool_harvest_context(context)
    if name == "box_context":
        return _tool_box_context(context, args)
    if name == "shortage_basis":
        return _tool_shortage_basis(context)
    raise ReviewError(f"未登记的工具：{name}")


def _resolve_source(
    context: dict[str, Any],
    history: list[dict[str, Any]],
    source: str,
) -> tuple[str, str] | None:
    source = source.strip()
    if source == "summary":
        return "装箱摘要", context["summary"]
    if source.startswith("metric:"):
        label = source.split(":", 1)[1]
        metric = next((item for item in context["metrics"] if item["label"] == label), None)
        if metric is None:
            return None
        return f"指标 · {label}", metric["value"]
    if source.startswith("box:"):
        rest = source.split(":", 1)[1]
        if "." not in rest:
            return None
        customer_id, field = rest.rsplit(".", 1)
        box = next((item for item in context["boxes"] if item["customer_id"] == customer_id), None)
        if box is None or field not in box:
            return None
        return f"箱 · {customer_id} · {field}", str(box[field])
    if source.startswith("stock:"):
        rest = source.split(":", 1)[1]
        if "." not in rest:
            return None
        veg, field = rest.rsplit(".", 1)
        row = next((item for item in context["stock"] if item["veg"] == veg), None)
        if row is None or field not in row:
            return None
        return f"库存 · {veg} · {field}", fmt_qty(row[field])
    if source.startswith("tool:"):
        try:
            step_no = int(source.split(":", 1)[1])
        except ValueError:
            return None
        step = next((item for item in history if int(item.get("step", 0)) == step_no), None)
        if step is None or step.get("error"):
            return None
        return f"工具 {step['tool']} 第 {step_no} 步", str(step.get("summary") or "")[:200]
    return None


def _normalize_citations(
    context: dict[str, Any],
    history: list[dict[str, Any]],
    raw: list[Citation],
) -> tuple[list[dict[str, str]], list[str]]:
    citations: list[dict[str, str]] = []
    dropped: list[str] = []
    seen: set[str] = set()
    for citation in raw:
        source = citation.source.strip()
        if not source or source in seen:
            continue
        resolved = _resolve_source(context, history, source)
        if resolved is None:
            dropped.append(source)
            continue
        label, value = resolved
        citations.append({"source": source, "label": label, "value": value})
        seen.add(source)
    return citations, dropped


SEVERITY_RANK = {"none": 0, "low": 1, "medium": 2, "high": 3}


def _parse_judgment(
    payload: dict[str, Any],
    context: dict[str, Any],
    history: list[dict[str, Any]],
) -> dict[str, Any]:
    try:
        judgment = Judgment.model_validate(payload)
    except ValidationError as exc:
        raise ReviewError(f"模型判断字段不符合约定：{exc.errors()[0].get('msg', '校验失败')}") from None
    citations, dropped = _normalize_citations(context, history, judgment.citations)
    counts = context["counts"]
    floor = "high" if counts["unresolved_boxes"] else ("medium" if counts["substitution_boxes"] else "none")
    if counts["paused"] or counts["preference_skips"]:
        floor = "low" if floor == "none" else floor
    severity: str = judgment.severity
    if SEVERITY_RANK[severity] < SEVERITY_RANK[floor]:
        severity = floor
    uncertainties = [str(item)[:400] for item in judgment.uncertainties] + [f"来源未定位：{item}" for item in dropped]
    if counts["unresolved_boxes"]:
        note = f"本次仍有 {counts['unresolved_boxes']} 箱缺菜，不能直接确认出库"
        if not any("缺菜" in item or "不能直接确认" in item for item in uncertainties):
            uncertainties.append(note)
    if not any("实际库存" in item or "冷链" in item for item in uncertainties):
        uncertainties.append(LIMITS)
    return {
        "severity": severity,
        "categories": [str(item)[:60] for item in judgment.categories],
        "rationale": judgment.rationale,
        "citations": citations,
        "uncertainties": uncertainties,
    }


def _parse_explanation(
    payload: dict[str, Any],
    context: dict[str, Any],
    history: list[dict[str, Any]],
) -> dict[str, Any]:
    try:
        explanation = Explanation.model_validate(payload)
    except ValidationError as exc:
        raise ReviewError(f"模型解释字段不符合约定：{exc.errors()[0].get('msg', '校验失败')}") from None
    citations, dropped = _normalize_citations(context, history, explanation.citations)
    counts = context["counts"]
    fact = (
        f"领域层结果：{counts['active']} 箱需要装，{counts['paused']} 户暂停，"
        f"{counts['substitution_boxes']} 箱发生替换，{counts['unresolved_boxes']} 箱仍缺菜；"
        f"替换 {counts['substitution_events']} 次，偏好跳过 {counts['preference_skips']} 行。"
    )
    points = [fact] + [str(item)[:500] for item in explanation.points]
    uncertainty = explanation.uncertainty
    if dropped:
        uncertainty = (uncertainty + "；" if uncertainty else "") + f"来源未定位：{', '.join(dropped)}"
    if not uncertainty:
        uncertainty = LIMITS
    return {
        "summary": explanation.summary,
        "points": points,
        "citations": citations,
        "uncertainty": uncertainty,
    }


def _parse_memo(
    payload: dict[str, Any],
    context: dict[str, Any],
    history: list[dict[str, Any]],
) -> dict[str, Any]:
    try:
        memo = Memo.model_validate(payload)
    except ValidationError as exc:
        raise ReviewError(f"模型生成字段不符合约定：{exc.errors()[0].get('msg', '校验失败')}") from None
    citations, dropped = _normalize_citations(context, history, memo.citations)
    body = memo.body.strip()
    if not body:
        raise ReviewError("模型没有生成可保存的装箱处置备忘录")
    counts = context["counts"]
    pending_notice = ""
    if counts["unresolved_boxes"]:
        pending_notice = (
            f"待处理：本周仍有 {counts['unresolved_boxes']} 箱缺菜；先补库存或改替换规则，未处理前不要确认出库。"
        )
        if pending_notice not in body:
            body = (body[: MAX_TEXT - len(pending_notice) - 2].rstrip() + "\n\n" + pending_notice).strip()
    elif counts["substitution_boxes"]:
        pending_notice = f"待核实：本周有 {counts['substitution_boxes']} 箱发生替换，出库前逐箱核对并告知客户。"
        if pending_notice not in body:
            body = (body[: MAX_TEXT - len(pending_notice) - 2].rstrip() + "\n\n" + pending_notice).strip()
    boundary = f"复核边界：{LIMITS}"
    if boundary not in body:
        body = (body[: MAX_TEXT - len(boundary) - 2].rstrip() + "\n\n" + boundary).strip()
    return {
        "title": memo.title,
        "body": body,
        "citations": citations,
        "dropped_sources": dropped,
        "pending_notice": pending_notice,
        "saved_at": "",
        "edited_at": "",
    }


def run_review(
    record: dict[str, Any], client: ModelClient, model_label: str = "", tool_executor: Callable[..., Any] | None = None
) -> dict[str, Any]:
    tool_call = tool_executor or execute_tool

    context = build_context(record)
    first = tool_call("harvest_context", {}, context)
    history: list[dict[str, Any]] = [
        {
            "step": 1,
            "tool": "harvest_context",
            "args": {},
            "summary": first["quick_summary"],
            "result": first,
        }
    ]
    stop_reason = "max_steps"
    for step_no in range(2, MAX_STEPS + 1):
        try:
            raw = client.plan_trace(context, history)
            decision = PlanDecision.model_validate(raw)
        except ModelError:
            raise
        except ValidationError:
            stop_reason = "invalid_action"
            break
        if decision.action == "finish":
            stop_reason = "finished"
            history.append(
                {
                    "step": step_no,
                    "tool": "finish",
                    "args": {},
                    "summary": decision.reason or "模型判断资料已足够，结束规划",
                    "result": {},
                }
            )
            break
        key = (decision.action, json.dumps(decision.args, ensure_ascii=False, sort_keys=True))
        if any(
            item["tool"] == decision.action
            and json.dumps(item.get("args", {}), ensure_ascii=False, sort_keys=True) == key[1]
            for item in history
        ):
            stop_reason = "duplicate_action"
            history.append(
                {
                    "step": step_no,
                    "tool": decision.action,
                    "args": decision.args,
                    "error": "重复调用同一工具和参数，已停止",
                    "summary": "重复动作，已停止",
                }
            )
            break
        try:
            tool_result = tool_call(decision.action, decision.args, context)
        except ReviewError as exc:
            stop_reason = "tool_error"
            history.append(
                {
                    "step": step_no,
                    "tool": decision.action,
                    "args": decision.args,
                    "error": str(exc),
                    "summary": f"工具失败：{exc}",
                }
            )
            continue
        history.append(
            {
                "step": step_no,
                "tool": decision.action,
                "args": decision.args,
                "summary": str(tool_result.get("summary") or "工具返回结果"),
                "result": tool_result,
            }
        )
    judgment = _parse_judgment(client.judge_trace(context, history), context, history)
    explanation = _parse_explanation(client.explain_trace(context, history, judgment), context, history)
    memo = _parse_memo(client.generate_memo(context, history, judgment, explanation), context, history)
    severity_label = {
        "none": "无风险",
        "low": "低风险",
        "medium": "中风险",
        "high": "高风险",
    }.get(judgment["severity"], judgment["severity"])
    return {
        "mode": "harvest-review",
        "source_record_id": context["record_id"],
        "source_revision": context["source"]["revision"],
        "source": context["source"],
        "title": f"装箱复核 · {context['week_label']}",
        "status": context["status"],
        "status_label": context["status_label"],
        "revision": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "model_label": model_label,
        "sent_scope": {
            "fields": "周单 ID、周起始日、箱数/暂停/替换/缺口指标、逐箱分配行、替换记录、库存缺口和工具返回",
            "excluded": "客户联系方式、模型 Key、设置文件、原始上传表单和服务器路径",
        },
        "judgment": judgment,
        "explanation": explanation,
        "memo": memo,
        "tool_trace": history,
        "stop_reason": stop_reason,
        "severity_label": severity_label,
        "counts": context["counts"],
        "summary": f"{severity_label} · {judgment['rationale'][:80]}",
    }


def review_markdown(review: dict[str, Any]) -> str:
    memo = review.get("memo") or {}
    judgment = review.get("judgment") or {}
    explanation = review.get("explanation") or {}
    lines = [
        f"# {memo.get('title', '装箱处置备忘录')}",
        "",
        f"- 源周单：{review.get('source_record_id', '')}",
        f"- 周次：{(review.get('source') or {}).get('week_label', '')}",
        f"- 判断：{review.get('severity_label', '')}",
        f"- 装箱状态：{review.get('status_label', '')}",
        "",
        "## 判断",
        "",
        str(judgment.get("rationale", "")),
        "",
    ]
    for item in judgment.get("uncertainties", []):
        lines.append(f"- 待核实：{item}")
    lines += ["", "### 判断引用", ""]
    for item in judgment.get("citations", []):
        lines.append(f"- `{item['source']}` · {item['label']}：{item['value']}")
    lines += ["", "## 解释", "", str(explanation.get("summary", "")), ""]
    for item in explanation.get("points", []):
        lines.append(f"- {item}")
    if explanation.get("uncertainty"):
        lines += ["", f"待核实：{explanation['uncertainty']}"]
    lines += ["", "## 工具轨迹", "", "| 步 | 工具 | 返回摘要 | 错误 |", "| --- | --- | --- | --- |"]
    for step in review.get("tool_trace", []):
        lines.append(
            f"| {step.get('step', '')} | `{step.get('tool', '')}` | "
            f"{str(step.get('summary', '')).replace('|', '/')} | {str(step.get('error', '') or '').replace('|', '/')} |"
        )
    lines += ["", "## 装箱处置备忘录", "", str(memo.get("body", "")), ""]
    if memo.get("edited_at"):
        lines.append(f"最后编辑：{memo['edited_at']}")
    return "\n".join(lines).rstrip() + "\n"


__all__ = [
    "ALLOWED_TOOLS",
    "Citation",
    "Explanation",
    "Judgment",
    "Memo",
    "PlanDecision",
    "ReviewError",
    "build_context",
    "execute_tool",
    "review_markdown",
    "run_review",
]

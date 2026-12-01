"""Generate deterministic tool-branch evidence for Harvest Box v0.1.5.

This script does not call a language model. It drives the real review loop with
a local deterministic decision class so the two planner branches are reproducible.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from harvest_box.app.review import review_markdown, run_review
from harvest_box.domain.allocate import seed_state

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "assets" / "evidence"


class DecisionClient:
    """A deterministic stand-in for the model port; not a language model."""

    def plan_trace(self, context: dict[str, Any], history: list[dict[str, Any]]) -> dict[str, Any]:
        counts = context["counts"]
        last = history[-1]["tool"]
        if last == "harvest_context":
            if counts["unresolved_boxes"] or counts["substitution_boxes"]:
                return {"action": "shortage_basis", "args": {}, "reason": "先读缺口与替换依据"}
            return {"action": "finish", "args": {}, "reason": "齐套，资料足够"}
        if last == "shortage_basis":
            if context["unresolved"]:
                return {"action": "box_context", "args": {"customer_id": context["unresolved"][0]["customer_id"]},
                        "reason": "核对受影响的箱"}
            return {"action": "finish", "args": {}, "reason": "只有替换，依据足够"}
        return {"action": "finish", "args": {}, "reason": "资料足够"}

    def judge_trace(self, context: dict[str, Any], history: list[dict[str, Any]]) -> dict[str, Any]:
        counts = context["counts"]
        if counts["unresolved_boxes"]:
            return {
                "severity": "high", "categories": ["缺菜", "替换", "暂停"],
                "rationale": f"{counts['active']} 箱有效，{counts['substitution_boxes']} 箱替换，"
                             f"{counts['unresolved_boxes']} 箱缺菜；不能直接确认。",
                "citations": [{"source": "metric:待处理", "label": "待处理"},
                              {"source": "box:C-07.short", "label": "受影响箱"},
                              {"source": "tool:2", "label": "缺口工具"}],
                "uncertainties": ["实际库存、称重和客户接受度未验证"],
            }
        return {
            "severity": "none", "categories": ["齐套"],
            "rationale": "本单齐套，无替换或缺口。",
            "citations": [{"source": "metric:待处理", "label": "待处理"}],
            "uncertainties": ["实际库存、称重和客户接受度未验证"],
        }

    def explain_trace(self, context: dict[str, Any], history: list[dict[str, Any]],
                      judgment: dict[str, Any]) -> dict[str, Any]:
        counts = context["counts"]
        if counts["unresolved_boxes"]:
            return {
                "summary": "先补缺口，再确认出库。",
                "points": ["郑家仍有缺口，替换箱也要逐箱核对。"],
                "citations": [{"source": "box:C-07.short", "label": "缺口"}],
                "uncertainty": "实际称重和配送未验证",
            }
        return {
            "summary": "本单齐套，可以进入确认前核对。",
            "points": ["没有替换或缺口。"],
            "citations": [{"source": "metric:待处理", "label": "待处理"}],
            "uncertainty": "实际称重和配送未验证",
        }

    def generate_memo(self, context: dict[str, Any], history: list[dict[str, Any]],
                      judgment: dict[str, Any], explanation: dict[str, Any]) -> dict[str, Any]:
        counts = context["counts"]
        if counts["unresolved_boxes"]:
            body = (
                f"本周 {counts['active']} 箱有效，{counts['paused']} 户暂停，"
                f"{counts['substitution_boxes']} 箱替换，{counts['unresolved_boxes']} 箱缺菜。\n"
                "郑家：胡萝卜仍有缺口，先补库存或调整替换规则。"
            )
        else:
            body = "本单齐套，没有替换或缺口；确认前核对实际称重和配送。"
        return {"title": "装箱处置备忘录（分支证据）", "body": body,
                "citations": [{"source": "metric:待处理", "label": "待处理"}]}

    def propose_fields(self, text: str) -> dict[str, Any]:
        return {"fields": {}, "missing": [], "notes": []}

    def test_connection(self) -> None:
        return None


def _record(stock: str, clean: bool) -> dict[str, Any]:
    state = seed_state()
    for item in state["stock"]:
        if item["veg"] == "胡萝卜":
            item["qty"] = stock
    if clean:
        state["customers"] = [{"id": "C-01", "name": "陈家", "box": "V1", "paused": False, "avoid": [], "note": ""}]
        state["substitutes"] = []
        state["stock"] = [
            {"id": "S-1", "veg": "胡萝卜", "qty": "2", "received_on": state["week_of"]},
            {"id": "S-2", "veg": "土豆", "qty": "2", "received_on": state["week_of"]},
            {"id": "S-3", "veg": "香菜", "qty": "1", "received_on": state["week_of"]},
        ]
    return {"id": "branch-clean" if clean else "branch-problem", "fields": {"revision": 1, "state": state}}


def _case(name: str, clean: bool) -> dict[str, Any]:
    review = run_review(_record("6", clean), DecisionClient(), "deterministic decisions")
    return {
        "name": name,
        "record_id": review["source_record_id"],
        "counts": review["counts"],
        "severity": review["judgment"]["severity"],
        "severity_label": review["severity_label"],
        "tools": [item["tool"] for item in review["tool_trace"]],
        "stop_reason": review["stop_reason"],
        "tool_step_count": len(review["tool_trace"]),
        "memo_has_pending": "待处理" in review["memo"]["body"] or "待核实" in review["memo"]["body"],
        "memo_excerpt": review["memo"]["body"][:240],
        "markdown_bytes": len(review_markdown(review).encode("utf-8")),
    }


def main() -> dict:
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    result = {
        "version": "v0.1.5",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "decision_source": "local deterministic decision class; not a language model",
        "cases": [
            _case("有替换且仍有缺口", False),
            _case("齐套", True),
        ],
    }
    path = EVIDENCE / "harvest-box-v0.1.5-plan-branches.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    result["evidence_file"] = str(path.relative_to(ROOT)).replace("\\", "/")
    result["evidence_bytes"] = path.stat().st_size
    result["evidence_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


if __name__ == "__main__":
    output = main()
    print(json.dumps(output, ensure_ascii=False, indent=2))

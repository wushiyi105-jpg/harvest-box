from __future__ import annotations

import copy
from typing import Any

import pytest
from fastapi.testclient import TestClient

import harvest_box.iface.web as web
from harvest_box.adapters.db import RevisionConflict
from harvest_box.app.review import ReviewError, build_context, execute_tool, review_markdown, run_review
from harvest_box.domain.allocate import seed_state
from harvest_box.iface.web import app


def _fp() -> str:
    from harvest_box.iface import web
    return web.review_task.config_fingerprint(web.settings_store.ai_config() or {})


class FakeClient:
    def plan_trace(self, context: dict[str, Any], history: list[dict[str, Any]]) -> dict[str, Any]:
        if context["counts"]["unresolved_boxes"]:
            if len(history) == 1:
                return {"action": "shortage_basis", "args": {}, "reason": "先看缺口"}
            if len(history) == 2:
                return {"action": "box_context", "args": {"customer_id": "C-07"}, "reason": "核对受影响箱"}
            return {"action": "finish", "args": {}, "reason": "资料足够"}
        if context["counts"]["substitution_boxes"]:
            if len(history) == 1:
                return {"action": "shortage_basis", "args": {}, "reason": "先看替换"}
            if len(history) == 2:
                return {"action": "box_context", "args": {"customer_id": "C-07"}, "reason": "核对替换箱"}
            return {"action": "finish", "args": {}, "reason": "资料足够"}
        return {"action": "finish", "args": {}, "reason": "齐套"}

    def judge_trace(self, context: dict[str, Any], history: list[dict[str, Any]]) -> dict[str, Any]:
        counts = context["counts"]
        severity = "high" if counts["unresolved_boxes"] else ("medium" if counts["substitution_boxes"] else "none")
        categories = []
        if counts["unresolved_boxes"]:
            categories.append("缺菜")
        if counts["substitution_boxes"]:
            categories.append("替换")
        if counts["paused"]:
            categories.append("暂停")
        citations = [
            {"source": "metric:待处理", "label": "待处理", "value": str(counts["unresolved_boxes"])},
            {"source": "metric:发生替换", "label": "发生替换", "value": str(counts["substitution_boxes"])},
        ]
        if counts["unresolved_boxes"]:
            citations.append({"source": "box:C-07.short", "label": "", "value": ""})
            citations.append({"source": "tool:2", "label": "", "value": ""})
        return {
            "severity": severity,
            "categories": categories,
            "rationale": f"本周 {counts['active']} 箱有效，{counts['substitution_boxes']} 箱替换，{counts['unresolved_boxes']} 箱缺菜。",
            "citations": citations,
            "uncertainties": ["实际库存和客户接受度未验证"],
        }

    def explain_trace(
        self,
        context: dict[str, Any],
        history: list[dict[str, Any]],
        judgment: dict[str, Any],
    ) -> dict[str, Any]:
        return {
            "summary": "先把替换和缺口处理完，再确认出库。",
            "points": ["郑家本周有替换或缺口，需要重点核对。"],
            "citations": [{"source": "box:C-07.status", "label": "", "value": ""}],
            "uncertainty": "实际称重和配送未验证",
        }

    def generate_memo(
        self,
        context: dict[str, Any],
        history: list[dict[str, Any]],
        judgment: dict[str, Any],
        explanation: dict[str, Any],
    ) -> dict[str, Any]:
        counts = context["counts"]
        return {
            "title": "本周装箱处置备忘录（草稿）",
            "body": (
                f"本周 {counts['active']} 箱有效，{counts['paused']} 户暂停，"
                f"{counts['substitution_boxes']} 箱替换，{counts['unresolved_boxes']} 箱待处理。\n"
                "郑家：核对替换菜和缺口后再出库。"
            ),
            "citations": [{"source": "metric:待处理", "label": "", "value": ""}],
        }

    def propose_fields(self, text: str) -> dict[str, Any]:
        return {"fields": {}, "missing": [], "notes": []}

    def test_connection(self) -> None:
        return None


class FakeSettings:
    def ai_config(self) -> dict[str, str]:
        return {"base_url": "http://stub/v1", "model": "stub-model", "api_key": "sk-test"}

    def ai_view(self) -> dict[str, Any]:
        return {"base_url": "http://stub/v1", "model": "stub-model", "configured": True, "verified": True}


class MemoryStore:
    def __init__(self) -> None:
        self.rows: dict[str, dict[str, Any]] = {}

    def save(self, kind: str, status: str, fields: dict[str, Any], result: dict[str, Any], record_id: str) -> str:
        self.rows[record_id] = {
            "id": record_id,
            "kind": kind,
            "status": status,
            "fields": copy.deepcopy(fields),
            "result": copy.deepcopy(result),
            "created_at": "2026-12-02T00:00:00+00:00",
            "updated_at": "2026-12-02T00:00:00+00:00",
        }
        return record_id

    def get(self, record_id: str) -> dict[str, Any] | None:
        row = self.rows.get(record_id)
        return copy.deepcopy(row) if row else None

    def update(
        self, record_id: str, expected_revision: int, status: str, fields: dict[str, Any], result: dict[str, Any]
    ) -> int:
        row = self.rows.get(record_id)
        if row is None:
            raise KeyError(record_id)
        current = int(row["fields"].get("revision", 0))
        if current != expected_revision:
            raise RevisionConflict(current)
        next_fields = copy.deepcopy(fields)
        next_fields["revision"] = current + 1
        row["fields"] = next_fields
        row["result"] = copy.deepcopy(result)
        return current + 1

    def list(self, kind: str, limit: int = 20) -> list[dict[str, Any]]:
        return []


def _record(stock: str = "6") -> dict[str, Any]:
    state = seed_state()
    for item in state["stock"]:
        if item["veg"] == "胡萝卜":
            item["qty"] = stock
    return {"id": "rec-test", "fields": {"revision": 1, "state": state}}


def test_context_counts_tools_and_rejects_arbitrary_paths():
    context = build_context(_record("6"))
    assert context["counts"]["active"] == 7
    assert context["counts"]["paused"] == 1
    assert context["counts"]["substitution_boxes"] == 2
    assert context["counts"]["unresolved_boxes"] == 1
    assert len(context["boxes"]) == 8
    assert next(row for row in context["stock"] if row["veg"] == "胡萝卜")["short"] == 1

    shortage = execute_tool("shortage_basis", {}, context)
    assert shortage["unresolved"][0]["customer_name"] == "郑家"
    assert shortage["safe_to_confirm"] is False
    box = execute_tool("box_context", {"customer_id": "C-07"}, context)
    assert "缺 1" in box["summary"]
    paused = execute_tool("box_context", {"customer_id": "C-08"}, context)
    assert "暂停" in paused["summary"]
    with pytest.raises(ReviewError):
        execute_tool("box_context", {"customer_id": "/etc/passwd"}, context)
    with pytest.raises(ReviewError):
        execute_tool("harvest_context", {"path": "/etc/passwd"}, context)


def test_run_review_high_risk_and_export():
    review = run_review(_record("6"), FakeClient(), "stub-model")
    assert review["judgment"]["severity"] == "high"
    assert review["counts"] == {
        "active": 7,
        "paused": 1,
        "substitution_boxes": 2,
        "unresolved_boxes": 1,
        "substitution_events": 2,
        "preference_skips": 1,
    }
    assert review["tool_trace"][1]["tool"] == "shortage_basis"
    assert review["tool_trace"][2]["tool"] == "box_context"
    assert review["tool_trace"][-1]["tool"] == "finish"
    assert any("缺菜" in item or "不能直接确认" in item for item in review["judgment"]["uncertainties"])
    assert "待处理" in review["memo"]["body"]
    assert "复核边界" in review["memo"]["body"]
    markdown = review_markdown(review)
    assert "## 工具轨迹" in markdown
    assert "metric:待处理" in markdown
    assert "郑家" in markdown


def test_clean_review_finishes_after_context():
    state = seed_state()
    state["customers"] = [{"id": "C-01", "name": "陈家", "box": "V1", "paused": False, "avoid": [], "note": ""}]
    state["substitutes"] = []
    state["stock"] = [
        {"id": "S-1", "veg": "胡萝卜", "qty": "2", "received_on": state["week_of"]},
        {"id": "S-2", "veg": "土豆", "qty": "2", "received_on": state["week_of"]},
        {"id": "S-3", "veg": "香菜", "qty": "1", "received_on": state["week_of"]},
    ]
    record = {"id": "rec-clean", "fields": {"revision": 1, "state": state}}
    review = run_review(record, FakeClient(), "stub-model")
    assert review["counts"]["unresolved_boxes"] == 0
    assert review["counts"]["substitution_boxes"] == 0
    assert review["judgment"]["severity"] == "none"
    assert [item["tool"] for item in review["tool_trace"]] == ["harvest_context", "finish"]
    assert review["memo"]["pending_notice"] == ""


def test_review_web_consent_save_conflict_and_markdown(monkeypatch):
    store = MemoryStore()
    monkeypatch.setattr(web, "store", store)
    monkeypatch.setattr(web, "settings_store", FakeSettings())
    monkeypatch.setattr(web, "build_model_client", lambda config: FakeClient())
    client = TestClient(app)

    state = seed_state()
    for item in state["stock"]:
        if item["veg"] == "胡萝卜":
            item["qty"] = "6"
    response = client.post(
        "/app/sessions/import",
        data={
            "customers": "name,box,paused\n"
            + "\n".join(f"{c['name']},{c['box']},{'yes' if c['paused'] else 'no'}" for c in state["customers"]),
            "boxes": "box,veg,kg\nV1,胡萝卜,1\nV1,土豆,2\nV2,胡萝卜,2\nV2,土豆,2",
            "stock": "veg,kg\n胡萝卜,6\n土豆,16",
            "week_of": "2026-11-30",
        },
        follow_redirects=False,
    )
    assert response.status_code == 303
    source_url = response.headers["location"]
    source_id = source_url.rsplit("/", 1)[-1]

    consent = client.get(f"/app/sessions/{source_id}/review")
    assert consent.status_code == 200
    assert "复核前确认" in consent.text
    assert "不会发送" in consent.text

    missing = client.post(
        f"/app/sessions/{source_id}/review",
        data={"confirm_send": "", "base_revision": "1"},
    )
    assert missing.status_code == 400

    started = client.post(
        f"/app/sessions/{source_id}/review",
        data={"confirm_send": "yes", "config_fingerprint": _fp(), "base_revision": "1"},
        follow_redirects=False,
    )
    assert started.status_code == 303
    review_url = started.headers["location"]
    review_id = review_url.rsplit("/", 1)[-1]

    page = client.get(review_url)
    assert page.status_code == 200
    assert "高风险" in page.text
    assert "工具轨迹" in page.text
    assert "保存备忘录" in page.text
    assert "metric:待处理" in page.text

    stale = client.get(review_url)
    assert 'name="expected_revision" value="1"' in stale.text

    saved = client.post(
        f"/app/reviews/{review_id}/memo",
        data={"memo_title": "本周装箱处置", "memo_body": "人工确认：先补胡萝卜。", "expected_revision": "1"},
        follow_redirects=False,
    )
    assert saved.status_code == 303
    assert saved.headers["location"].endswith("?saved=1")
    saved_page = client.get(saved.headers["location"])
    assert "装箱处置备忘录已保存" in saved_page.text
    assert "人工确认：先补胡萝卜。" in saved_page.text

    conflict = client.post(
        f"/app/reviews/{review_id}/memo",
        data={"memo_title": "本周装箱处置", "memo_body": "旧页面这次编辑不能丢。", "expected_revision": "1"},
    )
    assert conflict.status_code == 409
    assert "页面已更新" in conflict.text
    assert "旧页面这次编辑不能丢。" in conflict.text
    assert 'name="expected_revision" value="2"' in conflict.text

    recovered = client.post(
        f"/app/reviews/{review_id}/memo",
        data={"memo_title": "本周装箱处置", "memo_body": "旧页面这次编辑不能丢。", "expected_revision": "2"},
        follow_redirects=False,
    )
    assert recovered.status_code == 303

    exported = client.get(f"/app/reviews/{review_id}.md")
    assert exported.status_code == 200
    assert "旧页面这次编辑不能丢。" in exported.text
    assert "## 工具轨迹" in exported.text


class FeedbackClient(FakeClient):
    """同一条箱单里按上一步工具的真实返回值改选动作。"""

    def plan_trace(self, context, history):
        last = history[-1]
        if last["tool"] == "harvest_context":
            return {"action": "shortage_basis", "args": {}, "reason": "先看缺口依据"}
        if last["tool"] == "shortage_basis":
            if last.get("error"):
                return {"action": "finish", "args": {}, "reason": "缺口依据读取失败，停止并请人工确认"}
            unresolved = last.get("result", {}).get("unresolved") or []
            if unresolved:
                return {
                    "action": "box_context",
                    "args": {"customer_id": unresolved[0]["customer_id"]},
                    "reason": "读到未解决箱，核对第一箱",
                }
            return {"action": "finish", "args": {}, "reason": "工具返回无缺口，结束"}
        return {"action": "finish", "args": {}, "reason": "资料足够"}


def test_same_planner_branches_on_controlled_tool_result(monkeypatch):
    import harvest_box.app.review as review_mod

    record = _record("6")
    real = review_mod.execute_tool
    mode = {"value": "dirty"}

    def controlled(name, args, context):
        if name == "shortage_basis":
            if mode["value"] == "error":
                raise review_mod.ReviewError("缺口依据暂时不可读")
            if mode["value"] == "clean":
                return {
                    "unresolved": [],
                    "substitutions": [],
                    "actions": [],
                    "safe_to_confirm": True,
                    "summary": "本周无缺口，可继续人工确认。",
                }
        return real(name, args, context)

    monkeypatch.setattr(review_mod, "execute_tool", controlled)
    model = FeedbackClient()

    dirty = run_review(record, model, model_label="fake")
    assert dirty["tool_trace"][1]["tool"] == "shortage_basis"
    assert dirty["tool_trace"][2]["tool"] == "box_context"
    assert (
        dirty["tool_trace"][2]["args"]["customer_id"]
        == dirty["tool_trace"][1]["result"]["unresolved"][0]["customer_id"]
    )

    mode["value"] = "clean"
    clean = run_review(record, model, model_label="fake")
    assert clean["tool_trace"][1]["result"]["unresolved"] == []
    assert clean["tool_trace"][2]["tool"] == "finish"

    mode["value"] = "error"
    failed = run_review(record, model, model_label="fake")
    assert "不可读" in failed["tool_trace"][1]["error"]
    assert failed["tool_trace"][2]["tool"] == "finish"
    assert "读取失败" in failed["tool_trace"][2]["summary"]

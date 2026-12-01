"""Local OpenAI-compatible test double for Harvest Box AI review evidence.

It is NOT a language model. It exercises the real HTTP adapter, tool planning,
judgment, explanation, memo save and revision-conflict paths without a key.
"""
from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


def _review_response(system: str, payload: dict) -> dict | None:
    if "Harvest Box 装箱复核规划器" in system:
        history = payload.get("history") or []
        context = payload.get("context") or {}
        last = history[-1] if history else {}
        counts = context.get("counts") or {}
        tool = last.get("tool")
        if tool == "harvest_context":
            action = "shortage_basis" if (counts.get("unresolved_boxes") or counts.get("substitution_boxes")) else "finish"
        elif tool == "shortage_basis":
            action = "box_context" if (context.get("unresolved") or context.get("substitutions")) else "finish"
        else:
            action = "finish"
        args: dict = {}
        if action == "box_context":
            if context.get("unresolved"):
                args = {"customer_id": context["unresolved"][0]["customer_id"]}
            elif context.get("substitutions"):
                args = {"customer_id": context["substitutions"][0]["customer_id"]}
        return {"action": action, "args": args, "reason": f"根据 {tool} 的真实返回继续"}
    if "Harvest Box 装箱风险判断" in system:
        context = payload.get("context") or {}
        counts = context.get("counts") or {}
        severity = "high" if counts.get("unresolved_boxes") else ("medium" if counts.get("substitution_boxes") else "none")
        categories = []
        if counts.get("unresolved_boxes"):
            categories.append("缺菜")
        if counts.get("substitution_boxes"):
            categories.append("替换")
        if counts.get("paused"):
            categories.append("暂停")
        if counts.get("preference_skips"):
            categories.append("偏好跳过")
        if not categories:
            categories.append("齐套")
        box_source = "metric:待处理"
        if context.get("unresolved"):
            row = context["unresolved"][0]
            box_source = f"box:{row['customer_id']}.short"
        elif context.get("substitutions"):
            row = context["substitutions"][0]
            box_source = f"box:{row['customer_id']}.status"
        return {
            "severity": severity,
            "categories": categories,
            "rationale": (
                f"本周 {counts.get('active', 0)} 箱有效，{counts.get('substitution_boxes', 0)} 箱替换，"
                f"{counts.get('unresolved_boxes', 0)} 箱缺菜；"
                + ("不能直接确认出库。" if counts.get("unresolved_boxes") else "出库前仍需核对替换和实际称重。")
            ),
            "citations": [
                {"source": "metric:待处理", "label": "待处理"},
                {"source": "metric:发生替换", "label": "发生替换"},
                {"source": box_source, "label": "受影响箱"},
                {"source": "tool:2", "label": "缺口/替换依据"},
            ],
            "uncertainties": ["实际库存、称重和客户接受度未验证"],
        }
    if "Harvest Box 装箱结果解释" in system:
        context = payload.get("context") or {}
        counts = context.get("counts") or {}
        names = sorted({item.get("customer_name", "") for item in context.get("unresolved", []) + context.get("substitutions", [])})
        return {
            "summary": "本周先把缺菜和替换处理完，再进入确认前核对。",
            "points": [
                f"本周 {counts.get('active', 0)} 箱有效，{counts.get('paused', 0)} 户暂停，"
                f"{counts.get('substitution_boxes', 0)} 箱替换，{counts.get('unresolved_boxes', 0)} 箱缺菜。",
                f"需要重点核对：{'、'.join(names) if names else '没有替换或缺口，直接核对称重和配送'}。",
            ],
            "citations": [
                {"source": "metric:待处理", "label": "待处理"},
                {"source": "tool:2", "label": "缺口/替换依据"},
            ],
            "uncertainty": "实际称重、冷链和配送未验证",
        }
    if "Harvest Box 装箱处置备忘录" in system:
        context = payload.get("context") or {}
        counts = context.get("counts") or {}
        subs = context.get("substitutions") or []
        unresolved = context.get("unresolved") or []
        sub_text = "；".join(
            f"{item.get('customer_name', '')} {item.get('from', '')}→{item.get('to', '')} "
            f"{item.get('qty', 0)} {item.get('unit', 'kg')}"
            for item in subs
        ) or "无替换"
        unresolved_text = "；".join(
            f"{item.get('customer_name', '')} 缺 {item.get('veg', '')} {item.get('short', 0)} {item.get('unit', 'kg')}"
            for item in unresolved
        ) or "无未处理缺口"
        return {
            "title": "本周装箱处置备忘录（草稿）",
            "body": (
                f"一、周次：{((context.get('source') or {}).get('week_label') or context.get('week_label'))}，"
                f"记录 {context.get('record_id', '')}。\n"
                f"二、结果：{counts.get('active', 0)} 箱有效，{counts.get('paused', 0)} 户暂停，"
                f"{counts.get('substitution_boxes', 0)} 箱替换，{counts.get('unresolved_boxes', 0)} 箱缺菜。\n"
                f"三、替换：{sub_text}。\n"
                f"四、缺口：{unresolved_text}。\n"
                "五、处置：先补缺口或调整替换规则，再逐箱核对替换菜和数量。\n"
                "六、待核实：实际库存、称重、冷链、配送和客户是否接受替换。"
            ),
            "citations": [
                {"source": "metric:待处理", "label": "待处理"},
                {"source": "metric:发生替换", "label": "发生替换"},
            ],
        }
    return None


class Handler(BaseHTTPRequestHandler):
    server_version = "HarvestBoxLocalStub/0.0"
    log_path: Path | None = None

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8"))
            messages = payload.get("messages") or []
            system = next((m.get("content", "") for m in messages if m.get("role") == "system"), "")
            user = next((m.get("content", "") for m in reversed(messages) if m.get("role") == "user"), "")
        except (json.JSONDecodeError, AttributeError):
            self.send_error(400, "bad json")
            return
        if "只回复 ok" in user:
            content = "ok"
        else:
            try:
                review = _review_response(system, json.loads(user))
            except (json.JSONDecodeError, AttributeError):
                review = None
            content = json.dumps(
                review if review is not None else {"fields": {}, "missing": [], "notes": []},
                ensure_ascii=False,
            )
        body = json.dumps({"choices": [{"message": {"content": content}}]}, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        if self.log_path:
            with self.log_path.open("a", encoding="utf-8") as out:
                out.write(json.dumps({"user": user, "returned": json.loads(content)}, ensure_ascii=False) + "\n")

    def log_message(self, format: str, *args: object) -> None:
        return


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8811)
    parser.add_argument("--log", default="")
    args = parser.parse_args()
    Handler.log_path = Path(args.log) if args.log else None
    if Handler.log_path:
        Handler.log_path.parent.mkdir(parents=True, exist_ok=True)
        Handler.log_path.write_text("", encoding="utf-8")
    ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()

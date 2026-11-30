"""Capture Harvest Box v0.1.3 UI evidence with Edge + Playwright.

Run the local server separately, then:
    python scripts/capture_ui.py --base-url http://127.0.0.1:8790
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / "assets" / "shots"
EVIDENCE = ROOT / "assets" / "evidence"
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def shot(page, name: str) -> dict:
    path = SHOTS / f"harvest-box-v0.1.3-{name}.png"
    page.add_style_tag(content=".top{position:static!important}")
    page.screenshot(path=str(path), full_page=True)
    box = page.evaluate(
        "() => ({w: window.innerWidth, h: document.documentElement.scrollHeight, "
        "sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth})"
    )
    return {
        "name": name,
        "file": str(path.relative_to(ROOT)).replace("\\", "/"),
        "width": box["w"],
        "height": box["h"],
        "scroll_width": box["sw"],
        "client_width": box["cw"],
        "no_horizontal_overflow": box["sw"] <= box["cw"],
        "bytes": path.stat().st_size,
        "sha256": sha(path),
    }


def submit(page, selector: str):
    with page.expect_navigation():
        page.locator(selector).click()
    page.wait_for_load_state("networkidle")


def fill_stock(page, lot: str):
    form = page.locator("form[action$='/stock']")
    form.locator("input[name=stock_id]").fill(lot)
    form.locator("input[name=veg]").fill("土豆")
    form.locator("input[name=qty]").fill("1")
    form.locator("input[name=received_on]").fill("2026-11-30")


def main() -> dict:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8790")
    args = parser.parse_args()
    base = args.base_url.rstrip("/")
    SHOTS.mkdir(parents=True, exist_ok=True)
    EVIDENCE.mkdir(parents=True, exist_ok=True)

    checks: dict = {}
    shots: list[dict] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=EDGE, headless=True)
        desktop = browser.new_context(viewport={"width": 1280, "height": 900})
        page = desktop.new_page()

        page.goto(f"{base}/")
        page.wait_for_load_state("networkidle")
        body = page.locator("body").inner_text()
        checks["landing_headline"] = "今天少两筐菜，先知道哪一箱要换。" in body
        checks["landing_sample_summary"] = "7 箱需要装，1 户暂停，1 箱发生替换，0 箱仍缺菜。" in body
        checks["landing_preview_boxes"] = page.locator(".box-mini").count()
        shots.append(shot(page, "landing-1280"))

        page.goto(f"{base}/app")
        page.wait_for_load_state("networkidle")
        checks["workbench_start_cards"] = page.locator(".start-card").count() == 2
        checks["workbench_sample_metrics"] = page.locator(".metrics .metric").count() == 4
        shots.append(shot(page, "workbench-1280"))

        submit(page, "button:has-text('打开样例周')")
        session_url = page.url
        session_id = session_url.split("/app/sessions/")[1].split("?")[0]
        body = page.locator("body").inner_text()
        checks["sample_summary"] = "7 箱需要装，1 户暂停，1 箱发生替换，0 箱仍缺菜。" in body
        checks["sample_boxes"] = page.locator(".box-card").count() == 8
        checks["sample_substituted_boxes"] = page.locator(".box-card.substituted").count() == 1
        checks["sample_paused_boxes"] = page.locator(".box-card.paused").count() == 1
        checks["sample_stock_tickets"] = page.locator(".stock-ticket").count() == 4
        checks["sample_revision"] = "revision 1" in body
        checks["sample_entry_forms"] = page.locator("details.entry-card").count() == 4
        checks["desktop_primary_button_height"] = page.locator(".session-actions a.btn").first.evaluate(
            "el => Math.round(el.getBoundingClientRect().height)"
        )
        shots.append(shot(page, "session-1280"))

        page.goto(f"{base}/app/sessions/{session_id}/picking")
        page.wait_for_load_state("networkidle")
        body = page.locator("body").inner_text()
        checks["picking_rows"] = page.locator(".mini-table tbody tr").count()
        checks["picking_has_substitution"] = "郑家" in body and "白萝卜" in body
        checks["picking_print_button"] = page.locator("button:has-text('打印拣货单')").is_visible()
        shots.append(shot(page, "picking-1280"))

        request = desktop.request
        for name, suffix in [
            ("seed-picking", "picking.csv"),
            ("seed-boxes", "boxes.csv"),
            ("seed-report", "picking.md"),
        ]:
            response = request.get(f"{base}/app/sessions/{session_id}/{suffix}")
            assert response.status == 200, (suffix, response.status)
            (EVIDENCE / f"harvest-box-v0.1.3-{name}.{'csv' if suffix.endswith('csv') else 'md'}").write_bytes(response.body())

        page.goto(f"{base}/app/sessions/{session_id}")
        page.wait_for_load_state("networkidle")
        confirm = page.locator("form[action$='/confirm']")
        confirm.locator("input[name=confirmed_by]").fill("罗师傅")
        with page.expect_navigation():
            confirm.locator("button").click()
        page.wait_for_load_state("networkidle")
        body = page.locator("body").inner_text()
        checks["confirmed_page"] = "已由" in body and "罗师傅" in body
        checks["confirmed_revision"] = "revision 2" in body
        shots.append(shot(page, "session-confirmed-1280"))

        confirmed_md = request.get(f"{base}/app/sessions/{session_id}/picking.md")
        assert confirmed_md.status == 200
        (EVIDENCE / "harvest-box-v0.1.3-confirmed-report.md").write_bytes(confirmed_md.body())
        checks["confirmed_export_has_name"] = "罗师傅" in confirmed_md.text()

        locked = request.post(
            f"{base}/app/sessions/{session_id}/stock",
            form={
                "base_revision": "2",
                "stock_id": "S-LOCKED",
                "veg": "土豆",
                "qty": "1",
                "received_on": "2026-11-30",
            },
        )
        checks["confirmed_lock_400"] = locked.status == 400 and "已确认" in locked.text()

        page.goto(f"{base}/app")
        page.wait_for_load_state("networkidle")
        submit(page, "button:has-text('打开样例周')")
        error_url = page.url
        error_id = error_url.split("/app/sessions/")[1].split("?")[0]

        page.goto(error_url)
        page.wait_for_load_state("networkidle")
        page.locator("details.entry-card summary").filter(has_text="登记实收").click()
        fill_stock(page, "S-261130-CARROT")
        submit(page, "form[action$='/stock'] button:has-text('保存实收并重算')")
        checks["duplicate_400"] = "实收批号重复" in page.locator("body").inner_text()
        shots.append(shot(page, "duplicate-400-1280"))

        stale1 = desktop.new_page()
        stale2 = desktop.new_page()
        stale1.goto(error_url)
        stale2.goto(error_url)
        stale1.wait_for_load_state("networkidle")
        stale2.wait_for_load_state("networkidle")
        stale1.locator("details.entry-card summary").filter(has_text="登记实收").click()
        fill_stock(stale1, "S-UI-STALE-A")
        submit(stale1, "form[action$='/stock'] button:has-text('保存实收并重算')")
        stale2.locator("details.entry-card summary").filter(has_text="登记实收").click()
        fill_stock(stale2, "S-UI-STALE-B")
        submit(stale2, "form[action$='/stock'] button:has-text('保存实收并重算')")
        checks["stale_409"] = "页面已更新" in stale2.locator("body").inner_text()
        shots.append(shot(stale2, "stale-409-1280"))

        page.goto(f"{base}/app")
        page.wait_for_load_state("networkidle")
        submit(page, "button:has-text('打开样例周')")
        clean_url = page.url
        clean_id = clean_url.split("/app/sessions/")[1].split("?")[0]

        page.goto(f"{base}/app")
        page.wait_for_load_state("networkidle")
        submit(page, "button:has-text('新建空白周')")
        blank_url = page.url
        blank_id = blank_url.split("/app/sessions/")[1].split("?")[0]
        checks["blank_empty_state"] = "空白周" in page.locator("body").inner_text()
        blank_md = request.get(f"{base}/app/sessions/{blank_id}/picking.md")
        (EVIDENCE / "harvest-box-v0.1.3-empty-report.md").write_bytes(blank_md.body())

        mobile = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)
        mp = mobile.new_page()
        mp.goto(clean_url)
        mp.wait_for_load_state("networkidle")
        checks["clean_mobile_revision"] = "revision 1" in mp.locator("body").inner_text()
        checks["mobile_button_height"] = mp.locator(".session-actions a.btn").first.evaluate(
            "el => Math.round(el.getBoundingClientRect().height)"
        )
        checks["mobile_box_columns"] = mp.locator(".box-card").count()
        shots.append(shot(mp, "session-390"))

        mp.goto(f"{base}/app/records")
        mp.wait_for_load_state("networkidle")
        checks["records_rows"] = mp.locator(".record-row").count()
        shots.append(shot(mp, "records-390"))

        mp.goto(f"{base}/app/settings")
        mp.wait_for_load_state("networkidle")
        shots.append(shot(mp, "settings-390"))

        mp.goto(f"{base}/app/sessions/{blank_id}")
        mp.wait_for_load_state("networkidle")
        shots.append(shot(mp, "blank-390"))

        m768 = browser.new_context(viewport={"width": 768, "height": 900}, device_scale_factor=1)
        p768 = m768.new_page()
        p768.goto(clean_url)
        p768.wait_for_load_state("networkidle")
        shots.append(shot(p768, "session-768"))

        m360 = browser.new_context(viewport={"width": 360, "height": 800}, device_scale_factor=1)
        p360 = m360.new_page()
        p360.goto(clean_url)
        p360.wait_for_load_state("networkidle")
        shots.append(shot(p360, "session-360"))

        focus = mobile.new_page()
        focus.set_viewport_size({"width": 390, "height": 520})
        focus.goto(f"{base}/app/sessions/{blank_id}")
        focus.wait_for_load_state("networkidle")
        focus.locator("details.entry-card summary").filter(has_text="登记实收").click()
        focus.locator("form[action$='/stock'] input[name=stock_id]").focus()
        checks["focus_form_visible"] = focus.locator("form[action$='/stock'] input[name=stock_id]").is_visible()
        shots.append(shot(focus, "focus-390x520"))

        browser.close()

    checks["all_no_horizontal_overflow"] = all(s["no_horizontal_overflow"] for s in shots)
    out = {
        "version": "v0.1.3",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "base_url": base,
        "session_id": session_id,
        "error_session_id": error_id,
        "blank_session_id": blank_id,
        "clean_session_id": clean_id,
        "checks": checks,
        "shots": shots,
        "shot_count": len(shots),
        "exports": [
            "assets/evidence/harvest-box-v0.1.3-seed-picking.csv",
            "assets/evidence/harvest-box-v0.1.3-seed-boxes.csv",
            "assets/evidence/harvest-box-v0.1.3-seed-report.md",
            "assets/evidence/harvest-box-v0.1.3-confirmed-report.md",
            "assets/evidence/harvest-box-v0.1.3-empty-report.md",
        ],
    }
    (EVIDENCE / "harvest-box-v0.1.3-ui.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return out


if __name__ == "__main__":
    result = main()
    print(json.dumps({k: v for k, v in result.items() if k not in {"shots", "checks"}}, ensure_ascii=False, indent=2))
    print(json.dumps(result["checks"], ensure_ascii=False, indent=2))
    print(f"shots={result['shot_count']}")

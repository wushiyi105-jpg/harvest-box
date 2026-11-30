import pytest

from harvest_box.domain.allocate import (
    DomainError,
    add_stock,
    build_report,
    confirm_state,
    empty_state,
    export_boxes_csv,
    export_markdown,
    export_picking_csv,
    seed_state,
    state_from_csv,
)
from harvest_box.iface.config import PRODUCT


def _box(report, name):
    return next(box for box in report["boxes"] if box["customer"]["name"] == name)


def _stock(report, veg):
    return next(row for row in report["picking"] if row["veg"] == veg)


def test_seed_handles_pause_preference_and_substitution():
    report = build_report(seed_state("2026-11-30"))

    assert report["status"] == "substituted"
    assert report["active_count"] == 7
    assert report["paused_count"] == 1
    assert report["substitution_count"] == 1
    assert report["unresolved_count"] == 0

    chen = _box(report, "陈家")
    assert chen["status"] == "preference"
    cilantro = next(line for line in chen["lines"] if line["veg"] == "香菜")
    assert cilantro["line_status"] == "preference"
    assert cilantro["allocated"] == 0

    sun = _box(report, "孙家")
    assert sun["status"] == "paused"
    assert sun["lines"] == []

    zheng = _box(report, "郑家")
    assert zheng["status"] == "substituted"
    carrot = next(line for line in zheng["lines"] if line["veg"] == "胡萝卜")
    assert carrot["allocated"] == 0
    assert carrot["replacement_to"] == "白萝卜"
    assert carrot["replacement_qty"] == 2
    assert carrot["short_qty"] == 0
    assert report["substitutions"][0]["customer_name"] == "郑家"

    carrot_stock = _stock(report, "胡萝卜")
    assert carrot_stock["received"] == 7
    assert carrot_stock["required"] == 9
    assert carrot_stock["allocated"] == 7
    assert carrot_stock["replacement_out"] == 2
    assert carrot_stock["short"] == 0
    assert _stock(report, "白萝卜")["replacement_in"] == 2


def test_missing_substitute_becomes_unresolved_partial():
    state = seed_state("2026-11-30")
    state["stock"] = [lot for lot in state["stock"] if lot["veg"] != "白萝卜"]
    report = build_report(state)

    assert report["status"] == "partial"
    assert report["unresolved_count"] == 1
    assert _box(report, "郑家")["status"] == "partial"
    assert _stock(report, "胡萝卜")["short"] == 2
    assert report["unresolved"][0]["short"] == 2


def test_confirm_locks_the_week_and_keeps_confirmation():
    state = confirm_state(seed_state("2026-11-30"), "罗师傅", "2026-11-30T18:00:00+08:00")
    report = build_report(state)

    assert report["status"] == "confirmed"
    assert report["status_label"] == "已确认"
    assert report["confirmed_by"] == "罗师傅"
    assert "已确认" in report["summary"]


def test_empty_week_cannot_be_confirmed():
    assert build_report(empty_state("2026-11-30"))["status"] == "empty"
    with pytest.raises(DomainError, match="没有有效箱"):
        confirm_state(empty_state("2026-11-30"), "罗师傅", "2026-11-30T18:00:00+08:00")


def test_duplicate_stock_lot_is_rejected():
    state = seed_state("2026-11-30")
    with pytest.raises(DomainError, match="重复"):
        add_stock(state, {
            "stock_id": "S-261130-CARROT",
            "veg": "胡萝卜",
            "qty": "1",
            "unit": "kg",
            "received_on": "2026-11-30",
        })


def test_csv_import_uses_same_reporting_engine():
    state = state_from_csv(PRODUCT["sample"], "2026-11-30")
    report = build_report(state)

    assert report["active_count"] == 7
    assert report["paused_count"] == 1
    assert report["status"] == "partial"
    assert "郑家" in {box["customer"]["name"] for box in report["boxes"]}


def test_exports_carry_stock_and_box_evidence():
    report = build_report(seed_state("2026-11-30"))

    picking = export_picking_csv(report)
    boxes = export_boxes_csv(report)
    markdown = export_markdown(report)

    assert "replacement_in_kg" in picking
    assert "胡萝卜,7,9,7" in picking
    assert "已替换" in boxes
    assert "郑家" in boxes and "白萝卜" in boxes
    assert "## 总拣货表" in markdown
    assert "## 替换与待处理" in markdown
    assert "白萝卜 2 kg" in markdown

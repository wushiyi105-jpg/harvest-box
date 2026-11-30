from fastapi.testclient import TestClient

from harvest_box.iface.web import app


def _open_sample(client):
    response = client.post("/app/sessions/sample", data={"week_of": "2026-11-30"}, follow_redirects=False)
    assert response.status_code == 303
    return response.headers["location"]


def test_sample_session_workbench_and_exports():
    client = TestClient(app)
    url = _open_sample(client)

    page = client.get(url)
    assert page.status_code == 200
    assert "本周装箱" in page.text
    assert "陈家" in page.text and "孙家" in page.text
    assert "白萝卜" in page.text
    assert "revision 1" in page.text

    picking = client.get(f"{url}/picking")
    assert picking.status_code == 200
    assert "总拣货表" in picking.text

    picking_csv = client.get(f"{url}/picking.csv")
    assert picking_csv.status_code == 200
    assert "replacement_in_kg" in picking_csv.text
    assert "胡萝卜,7,9,7" in picking_csv.text

    boxes_csv = client.get(f"{url}/boxes.csv")
    assert boxes_csv.status_code == 200
    assert "郑家" in boxes_csv.text and "白萝卜" in boxes_csv.text

    markdown = client.get(f"{url}/picking.md")
    assert markdown.status_code == 200
    assert "## 总拣货表" in markdown.text
    assert "白萝卜 2 kg" in markdown.text


def test_confirm_then_stale_revision_returns_409():
    client = TestClient(app)
    url = _open_sample(client)

    confirmed = client.post(
        f"{url}/confirm",
        data={"base_revision": "1", "confirmed_by": "罗师傅"},
        follow_redirects=False,
    )
    assert confirmed.status_code == 303
    page = client.get(url)
    assert "已由" in page.text and "罗师傅" in page.text

    stale = client.post(
        f"{url}/stock",
        data={
            "base_revision": "1",
            "stock_id": "S-261130-EXTRA",
            "veg": "土豆",
            "qty": "1",
            "received_on": "2026-11-30",
        },
        follow_redirects=False,
    )
    assert stale.status_code == 409
    assert "页面已更新" in stale.text

    locked = client.post(
        f"{url}/stock",
        data={
            "base_revision": "2",
            "stock_id": "S-261130-LOCKED",
            "veg": "土豆",
            "qty": "1",
            "received_on": "2026-11-30",
        },
        follow_redirects=False,
    )
    assert locked.status_code == 400
    assert "已确认" in locked.text and "新建" in locked.text


def test_duplicate_stock_lot_returns_400():
    client = TestClient(app)
    url = _open_sample(client)

    response = client.post(
        f"{url}/stock",
        data={
            "base_revision": "1",
            "stock_id": "S-261130-CARROT",
            "veg": "胡萝卜",
            "qty": "1",
            "received_on": "2026-11-30",
        },
        follow_redirects=False,
    )
    assert response.status_code == 400
    assert "重复" in response.text


def test_blank_week_and_empty_confirm_are_explained():
    client = TestClient(app)
    response = client.post("/app/sessions/blank", data={"week_of": "2026-11-30"}, follow_redirects=False)
    assert response.status_code == 303
    url = response.headers["location"]

    page = client.get(url)
    assert page.status_code == 200
    assert "空白周" in page.text

    confirm = client.post(
        f"{url}/confirm",
        data={"base_revision": "1", "confirmed_by": "罗师傅"},
        follow_redirects=False,
    )
    assert confirm.status_code == 400
    assert "没有有效箱" in confirm.text


def test_creation_and_import_errors_stay_in_the_workbench():
    client = TestClient(app)

    bad_week = client.post("/app/sessions/sample", data={"week_of": "not-a-date"}, follow_redirects=False)
    assert bad_week.status_code == 400
    assert "YYYY-MM-DD" in bad_week.text

    empty_import = client.post(
        "/app/sessions/import",
        data={"customers": "", "boxes": "box,veg,kg\nV1,土豆,2", "stock": "veg,kg\n土豆,4"},
        follow_redirects=False,
    )
    assert empty_import.status_code == 400
    assert "客户为空" in empty_import.text


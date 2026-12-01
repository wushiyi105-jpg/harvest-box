from fastapi.testclient import TestClient

import harvest_box.iface.web as web
from harvest_box.iface.config import PRODUCT
from harvest_box.iface.settings_store import SettingsStore
from harvest_box.iface.web import app


def test_landing_and_workbench():
    client = TestClient(app)
    home = client.get("/")
    assert home.status_code == 200
    assert 'Harvest Box' in home.text
    assert "内置样例 · 同一份真实计算" in home.text
    assert client.get("/app").status_code == 200


def test_run_detail_export_and_settings():
    client = TestClient(app)
    response = client.post("/app/run", data=PRODUCT["sample"], follow_redirects=False)
    assert response.status_code == 303
    url = response.headers["location"]
    assert client.get(url).status_code == 200
    assert client.get(url + ".csv").status_code == 200
    assert client.get(url + ".md").status_code == 200
    assert client.get("/app/me").status_code == 200
    assert client.get("/app/settings").status_code == 200


def test_bad_input_returns_form_error():
    client = TestClient(app)
    response = client.post("/app/run", data={f["name"]: "" for f in PRODUCT["fields"]})
    assert response.status_code == 400
    assert "alert" in response.text


def test_settings_save_redirect_and_refresh_keep_values(monkeypatch, tmp_path):
    monkeypatch.setattr(web, "settings_store", SettingsStore(tmp_path / "settings.json"))
    client = TestClient(app)
    response = client.post(
        "/app/settings",
        data={"display_name": "测试配菜员", "unit": "箱"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.headers["location"] == "/app/settings?saved=1"

    saved = client.get("/app/settings?saved=1")
    assert saved.status_code == 200
    assert "设置已保存" in saved.text
    assert 'value="测试配菜员"' in saved.text
    assert 'value="箱"' in saved.text

    refreshed = client.get("/app/settings")
    assert refreshed.status_code == 200
    assert "设置已保存" not in refreshed.text
    assert 'value="测试配菜员"' in refreshed.text
    assert 'value="箱"' in refreshed.text

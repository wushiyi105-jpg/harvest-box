import json
import sqlite3
from pathlib import Path

from alembic import command
from alembic.config import Config

ROOT = Path(__file__).resolve().parents[1]


def _upgrade(db: Path) -> None:
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db}")
    command.upgrade(cfg, "head")


def test_alembic_upgrade_keeps_old_records_and_is_idempotent(tmp_path, monkeypatch):
    db = tmp_path / "old.db"
    fields = {"customers": "name,box,paused\n陈家,V1,no", "boxes": "box,veg,kg\nV1,土豆,2",
              "stock": "veg,kg\n土豆,4"}
    conn = sqlite3.connect(db)
    conn.execute(
        "CREATE TABLE records (id VARCHAR(24) NOT NULL, kind VARCHAR(48) NOT NULL, "
        "status VARCHAR(16) NOT NULL, fields JSON NOT NULL, result JSON NOT NULL, "
        "created_at DATETIME NOT NULL, updated_at DATETIME NOT NULL, PRIMARY KEY (id))"
    )
    conn.execute(
        "INSERT INTO records VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("legacy01", "harvest-box", "ok", json.dumps(fields), json.dumps({"summary": "旧记录"}),
         "2026-11-01 00:00:00", "2026-11-01 00:00:00"),
    )
    conn.commit()
    conn.close()

    monkeypatch.setenv("HARVEST_BOX_DB", str(db))
    _upgrade(db)
    _upgrade(db)

    conn = sqlite3.connect(db)
    assert conn.execute("SELECT id, kind FROM records").fetchall() == [("legacy01", "harvest-box")]
    assert conn.execute("SELECT version_num FROM alembic_version").fetchone() == ("0001",)
    conn.close()

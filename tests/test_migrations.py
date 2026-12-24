from __future__ import annotations

import contextlib
import io
import os
from pathlib import Path

from alembic import command
from alembic.config import Config


def _alembic_config(db_url: str) -> Config:
    root = Path(__file__).resolve().parent.parent
    cfg = Config(str(root / "alembic.ini"))
    cfg.set_main_option("script_location", str(root / "alembic"))
    os.environ["ALEMBIC_DATABASE_URL"] = db_url
    return cfg


def test_alembic_postgresql_offline_sql_generation() -> None:
    buf = io.StringIO()
    cfg = _alembic_config(
        "postgresql+asyncpg://erp_user:erp_secret@postgres:5432/printpack_erp"
    )
    try:
        with contextlib.redirect_stdout(buf):
            command.upgrade(cfg, "head", sql=True)
    finally:
        os.environ.pop("ALEMBIC_DATABASE_URL", None)

    sql_out = buf.getvalue()
    assert "CREATE EXTENSION IF NOT EXISTS vector" in sql_out
    assert "CREATE TABLE tenants" in sql_out
    assert "CREATE TABLE proforma_invoices" in sql_out
    assert "CREATE TABLE sales_orders" in sql_out
    assert "CREATE TABLE prepress_records" in sql_out
    assert "CREATE TABLE job_cards" in sql_out
    assert "UUID" in sql_out
    assert "NUMERIC(" in sql_out


def test_alembic_upgrade_check_downgrade_cycle(tmp_path: Path) -> None:
    db_file = tmp_path / "alembic_verify.db"
    cfg = _alembic_config(f"sqlite+aiosqlite:///{db_file.as_posix()}")
    try:
        command.upgrade(cfg, "head")
        command.check(cfg)
        command.downgrade(cfg, "base")
        command.upgrade(cfg, "head")
    finally:
        os.environ.pop("ALEMBIC_DATABASE_URL", None)

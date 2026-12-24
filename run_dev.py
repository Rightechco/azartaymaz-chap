"""Local instant-preview launcher (SQLite dev DB + auto-seeded demo factory + Uvicorn)."""

from __future__ import annotations

import asyncio
import os

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./printpack_dev.db")
os.environ.setdefault("ENVIRONMENT", "development")

import uvicorn  # noqa: E402

from app.core.database import get_engine, get_session_factory  # noqa: E402
from app.demo_seed import seed_demo_factory  # noqa: E402
from app.models_registry import Base  # noqa: E402


async def init_dev_db() -> None:
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = get_session_factory()
    async with session_factory() as session:
        await seed_demo_factory(session)


if __name__ == "__main__":
    asyncio.run(init_dev_db())
    port = int(os.environ.get("PORT", "8001"))
    uvicorn.run("app.main:app", host="127.0.0.1", port=port, reload=False)

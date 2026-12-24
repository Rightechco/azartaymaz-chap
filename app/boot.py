"""Container boot helper: runs Alembic migrations, optional demo seeding, and starts Uvicorn."""

from __future__ import annotations

import asyncio
import os
import subprocess
import sys

from app.core.database import get_session_factory
from app.demo_seed import seed_demo_factory


async def _seed_if_enabled() -> None:
    if os.getenv("SEED_DEMO", "false").lower() in {"1", "true", "yes"}:
        session_factory = get_session_factory()
        async with session_factory() as session:
            await seed_demo_factory(session)


def main() -> None:
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)
    asyncio.run(_seed_if_enabled())
    os.execvp(
        sys.executable,
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"],
    )


if __name__ == "__main__":
    main()

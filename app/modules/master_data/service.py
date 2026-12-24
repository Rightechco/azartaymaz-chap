from __future__ import annotations

import re
import uuid
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.master_data.models import Machine, MaterialItem, ToolingAsset

_CATEGORY_PREFIX = {
    "FILM_ROLL": "FLM",
    "INK": "INK",
    "SOLVENT": "SLV",
    "ADHESIVE": "ADH",
    "CORE_BOBBIN": "COR",
    "OTHER": "MAT",
}

_TOOL_PREFIX = {
    "PHOTOPOLYMER_PLATE": "PLT",
    "GRAVURE_CYLINDER": "CYL",
    "ROTARY_DIE_MOLD": "DIE",
}

_MACHINE_PREFIX = {
    "FLEXO_PRESS": "FLX",
    "GRAVURE_PRESS": "GRV",
    "LAMINATOR_SOLVENT": "LMS",
    "LAMINATOR_SOLVENTLESS": "LML",
    "SLITTER": "SLT",
    "DIE_CUTTER": "DCT",
}


def _slug_part(text: str, max_len: int = 6) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]", "", text.upper())
    return (cleaned or "GEN")[:max_len]


async def generate_material_code(
    db: AsyncSession, tenant_id: uuid.UUID, category: str, grade: str
) -> str:
    prefix = _CATEGORY_PREFIX.get(category, "MAT")
    grade_part = _slug_part(grade)
    count = await db.scalar(
        select(func.count(MaterialItem.id)).where(
            MaterialItem.tenant_id == tenant_id,
            MaterialItem.category == category,
        )
    )
    seq = int(count or 0) + 1
    return f"{prefix}-{grade_part}-{seq:04d}"


async def generate_tooling_code(
    db: AsyncSession, tenant_id: uuid.UUID, tool_type: str
) -> str:
    prefix = _TOOL_PREFIX.get(tool_type, "TOL")
    count = await db.scalar(
        select(func.count(ToolingAsset.id)).where(
            ToolingAsset.tenant_id == tenant_id,
            ToolingAsset.tool_type == tool_type,
        )
    )
    seq = int(count or 0) + 1
    return f"{prefix}-{seq:04d}"


async def generate_machine_code(
    db: AsyncSession, tenant_id: uuid.UUID, machine_type: str
) -> str:
    prefix = _MACHINE_PREFIX.get(machine_type, "MCH")
    count = await db.scalar(
        select(func.count(Machine.id)).where(
            Machine.tenant_id == tenant_id,
            Machine.machine_type == machine_type,
        )
    )
    seq = int(count or 0) + 1
    return f"{prefix}-{seq:02d}"


def compute_tooling_lifecycle(tool: ToolingAsset) -> tuple[Decimal, Decimal, bool]:
    rated = Decimal(tool.rated_life_meters)
    used = Decimal(tool.used_meters)
    remaining = max(Decimal("0"), rated - used)
    usage_pct = (
        (used / rated * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if rated > 0
        else Decimal("0.00")
    )
    alert = usage_pct >= Decimal(tool.lifecycle_alert_threshold_pct)
    return remaining, usage_pct, alert


async def record_tooling_run_meters(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    tooling_id: uuid.UUID | None,
    meters_printed: Decimal,
) -> ToolingAsset | None:
    """Deduct linear print run meters from cylinder/plate remaining life and raise lifecycle alerts."""
    if not tooling_id or meters_printed <= 0:
        return None
    tool = await db.scalar(
        select(ToolingAsset).where(
            ToolingAsset.id == tooling_id,
            ToolingAsset.tenant_id == tenant_id,
        )
    )
    if tool is None:
        return None
    tool.used_meters = Decimal(tool.used_meters) + Decimal(meters_printed)
    _, _, alert = compute_tooling_lifecycle(tool)
    if alert and tool.health_status == "ACTIVE":
        tool.health_status = (
            "NEEDS_RECHROME" if tool.tool_type == "GRAVURE_CYLINDER" else "NEEDS_REPLACEMENT"
        )
    await db.flush()
    return tool

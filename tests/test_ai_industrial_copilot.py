from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.demo_seed import DEMO_PASSWORD, seed_demo_factory
from tests.test_saas_rbac_and_flow import _login


@pytest.mark.asyncio
async def test_ai_industrial_copilot_and_anomalies_suite(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    # 1. Seed full factory telemetry across all 4 phases
    await seed_demo_factory(db_session)

    # 2. Login actors
    ceo = await _login(client, "alborz-pack", "ceo@alborz.ir", DEMO_PASSWORD)
    fm = await _login(client, "alborz-pack", "finmanager@alborz.ir", DEMO_PASSWORD)
    planner = await _login(client, "alborz-pack", "planner@alborz.ir", DEMO_PASSWORD)
    buyer = await _login(client, "alborz-pack", "buyer@kalleh.ir", DEMO_PASSWORD)

    hdr_ceo = {"Authorization": f"Bearer {ceo['access_token']}"}
    hdr_fm = {"Authorization": f"Bearer {fm['access_token']}"}
    hdr_planner = {"Authorization": f"Bearer {planner['access_token']}"}
    hdr_buyer = {"Authorization": f"Bearer {buyer['access_token']}"}

    # 3. RBAC Isolation: External B2B buyer is strictly blocked from internal AI Copilot
    res_b2b_chat = await client.post(
        "/api/v1/internal/ai/chat",
        headers=hdr_buyer,
        json={"message": "سلام، وضعیت کارخانه چطور است؟"},
    )
    assert res_b2b_chat.status_code == 403

    res_b2b_anomalies = await client.get(
        "/api/v1/internal/ai/diagnostics/anomalies",
        headers=hdr_buyer,
    )
    assert res_b2b_anomalies.status_code == 403

    res_b2b_brief = await client.get(
        "/api/v1/internal/ai/executive-brief",
        headers=hdr_buyer,
    )
    assert res_b2b_brief.status_code == 403

    # 4. Live Anomaly Diagnostic Engine (CEO & Planner access)
    res_anomalies = await client.get(
        "/api/v1/internal/ai/diagnostics/anomalies",
        headers=hdr_ceo,
    )
    assert res_anomalies.status_code == 200
    anomalies = res_anomalies.json()
    assert isinstance(anomalies, list)
    assert len(anomalies) > 0

    # Verify anomaly schema fields and non-empty Persian descriptions
    for item in anomalies:
        assert "id" in item
        assert "title" in item
        assert item["severity"] in {"CRITICAL", "WARNING", "INFO"}
        assert item["category"] in {"MAINTENANCE", "QUALITY", "FINANCIAL", "INVENTORY", "SCHEDULE"}
        assert len(item["description"]) > 0
        assert len(item["recommended_action_fa"]) > 0

    # Verify severity ordering: CRITICAL items should appear before INFO
    severities = [a["severity"] for a in anomalies]
    if "CRITICAL" in severities and "INFO" in severities:
        first_crit = severities.index("CRITICAL")
        last_info = len(severities) - 1 - severities[::-1].index("INFO")
        assert first_crit < last_info

    # 5. Executive 360-Degree Factory Health Brief
    res_brief = await client.get(
        "/api/v1/internal/ai/executive-brief",
        headers=hdr_planner,
    )
    assert res_brief.status_code == 200
    brief = res_brief.json()
    assert 0 <= brief["factory_health_score"] <= 100
    assert len(brief["status_headline_fa"]) > 0
    assert "oee_summary" in brief
    assert "production_volume_summary" in brief
    assert "financial_impact_summary" in brief
    assert len(brief["strategic_recommendations_fa"]) >= 1

    # 6. AI Industrial Copilot Chat - Natural Language Query Scenarios
    # Scenario A: OEE and Production Telemetry
    chat_oee = await client.post(
        "/api/v1/internal/ai/chat",
        headers=hdr_ceo,
        json={"message": "راندمان کلی ماشین‌آلات OEE و بیشترین علل توقفات چقدر است؟"},
    )
    assert chat_oee.status_code == 200
    data_oee = chat_oee.json()
    assert data_oee["intent"] == "OEE_ANALYSIS"
    assert "OEE" in data_oee["reply_fa"] or "راندمان" in data_oee["reply_fa"]
    assert "oee_estimate_pct" in data_oee["metrics_snapshot"]

    # Scenario B: Remnant Roll Matching (انبار ضایعات و رول‌های باقیمانده)
    chat_remnant = await client.post(
        "/api/v1/internal/ai/chat",
        headers=hdr_ceo,
        json={"message": "کدام رول‌های ته‌مانده در انبار قابل استفاده برای سفارش‌های بعدی هستند؟"},
    )
    assert chat_remnant.status_code == 200
    data_remnant = chat_remnant.json()
    assert data_remnant["intent"] == "WAREHOUSE_MRP_ANALYSIS"
    assert "ته‌مانده" in data_remnant["reply_fa"] or "باقیمانده" in data_remnant["reply_fa"]
    assert "remnant_rolls_available" in data_remnant["metrics_snapshot"]

    # Scenario C: Job Costing Variance & Financial Profitability
    chat_costing = await client.post(
        "/api/v1/internal/ai/chat",
        headers=hdr_fm,
        json={"message": "تحلیل بهای تمام شده واقعی سفارش‌ها و انحرافات سودآوری را گزارش بده"},
    )
    assert chat_costing.status_code == 200
    data_costing = chat_costing.json()
    assert data_costing["intent"] == "FINANCIAL_JOB_COSTING_ANALYSIS"
    assert "بهای تمام‌شده" in data_costing["reply_fa"] or "انحراف" in data_costing["reply_fa"]

    # Scenario D: Customer Credit & Sayadi Checks
    chat_credit = await client.post(
        "/api/v1/internal/ai/chat",
        headers=hdr_ceo,
        json={"message": "وضعیت اعتبار مشتریان و چک‌های صیادی برگشتی چگونه است؟"},
    )
    assert chat_credit.status_code == 200
    data_credit = chat_credit.json()
    assert data_credit["intent"] == "CREDIT_AND_SAYADI_CHECKS"
    assert "اعتبار" in data_credit["reply_fa"] or "صیادی" in data_credit["reply_fa"]

    # Scenario E: Tooling & Cylinder Wear Radar
    chat_tooling = await client.post(
        "/api/v1/internal/ai/chat",
        headers=hdr_planner,
        json={"message": "وضعیت استهلاک کلیشه و سیلندرهای هلیوگراور چطور است؟"},
    )
    assert chat_tooling.status_code == 200
    data_tooling = chat_tooling.json()
    assert data_tooling["intent"] == "TOOLING_LIFECYCLE_RADAR"
    assert "سیلندر" in data_tooling["reply_fa"] or "ابزار" in data_tooling["reply_fa"]

    # Scenario F: General Greeting / Executive Overview
    chat_general = await client.post(
        "/api/v1/internal/ai/chat",
        headers=hdr_ceo,
        json={"message": "سلام خسته نباشید، خلاصه ۳۶۰ درجه وضعیت کارخانه را بگو"},
    )
    assert chat_general.status_code == 200
    data_gen = chat_general.json()
    assert data_gen["intent"] == "EXECUTIVE_OVERVIEW"
    assert "سلامت عملیاتی" in data_gen["reply_fa"] or "شاخص‌های کلیدی" in data_gen["reply_fa"]
    assert len(data_gen["suggested_prompts"]) >= 2

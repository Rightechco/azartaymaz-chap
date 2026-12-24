from __future__ import annotations

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.modules.ai_assistant.router import router as ai_router
from app.modules.auth.router import auth_router, users_router
from app.modules.crm.router import router as crm_router
from app.modules.finance.router import router as finance_router
from app.modules.master_data.router import router as master_data_router
from app.modules.mes.router import router as mes_router
from app.modules.orders.router import router as orders_router
from app.modules.portal_b2b.router import router as b2b_portal_router
from app.modules.prepress.router import bale_webhook_router, router as prepress_router
from app.modules.pricing.router import router as pricing_router
from app.modules.tenants.router import internal_tenant_router, saas_router
from app.modules.warehouse.router import router as warehouse_router
from app.security.audit_router import router as audit_router
from app.web_demo.router import router as web_demo_router


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        version="0.4.0",
        description=(
            "Multi-Tenant SaaS ERP/MES/CRM for Flexo & Rotogravure Label and "
            "Cellophane Packaging Factories (Phases 1, 2, 3 & 4)."
        ),
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health", tags=["Health"])
    async def health_check() -> dict[str, str]:
        return {"status": "ok", "service": settings.APP_NAME}

    # Interactive Persian RTL Verification Console
    app.include_router(web_demo_router)

    # 1. Public SaaS Tenant Onboarding & Shared Auth (Next.js Cookies + Flutter Bearer)
    app.include_router(saas_router, prefix="/api/v1/saas")
    app.include_router(auth_router, prefix="/api/v1")

    # 2. Internal Factory ERP/CRM/Pricing/Prepress/Orders/AI Gateway
    internal_api = APIRouter(prefix="/api/v1/internal")
    internal_api.include_router(internal_tenant_router)
    internal_api.include_router(users_router)
    internal_api.include_router(audit_router)
    internal_api.include_router(master_data_router)
    internal_api.include_router(crm_router)
    internal_api.include_router(pricing_router)
    internal_api.include_router(orders_router)
    internal_api.include_router(prepress_router)
    internal_api.include_router(warehouse_router)
    internal_api.include_router(mes_router)
    internal_api.include_router(finance_router)
    internal_api.include_router(ai_router)
    app.include_router(internal_api)

    # 3. Isolated External B2B Customer Portal Gateway
    app.include_router(b2b_portal_router, prefix="/api/v1/portal")
    app.include_router(bale_webhook_router, prefix="/api/v1")

    return app


app = create_app()

"""Central import registry so Alembic and metadata.create_all discover every ORM table."""

from app.core.database import Base
from app.modules.auth.models import RefreshToken, User
from app.modules.crm.models import Customer, Lead, SampleRequest
from app.modules.finance.models import (
    FinancialInvoice,
    JobCostingSnapshot,
    MoadianSubmission,
    SayadiCheck,
    TreasuryTransaction,
)
from app.modules.master_data.models import Machine, MaterialItem, ToolingAsset
from app.modules.mes.models import InkDispenseLog, ProductionStationLog
from app.modules.orders.models import JobCard, SalesOrder
from app.modules.prepress.models import PrepressRecord
from app.modules.pricing.models import ProformaInvoice
from app.modules.tenants.models import Tenant
from app.modules.warehouse.models import DispatchNote, FinishedRollPackage, InventoryRoll
from app.security.audit import AuditLog

__all__ = [
    "AuditLog",
    "Base",
    "Customer",
    "DispatchNote",
    "FinancialInvoice",
    "FinishedRollPackage",
    "InkDispenseLog",
    "InventoryRoll",
    "JobCard",
    "JobCostingSnapshot",
    "Lead",
    "Machine",
    "MaterialItem",
    "MoadianSubmission",
    "PrepressRecord",
    "ProductionStationLog",
    "ProformaInvoice",
    "RefreshToken",
    "SalesOrder",
    "SampleRequest",
    "SayadiCheck",
    "Tenant",
    "ToolingAsset",
    "TreasuryTransaction",
    "User",
]

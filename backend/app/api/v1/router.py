from fastapi import APIRouter, Depends

from app.auth.dependencies import enforce_request_access
from app.auth.router import router as auth_router
from app.auth.router import security_router, team_router
from app.api.v1 import ai as ai_router
from app.api.v1 import alerts as alerts_router
from app.api.v1 import assistant as assistant_router
from app.api.v1 import anomalies as anomalies_router
from app.api.v1 import dashboard as dashboard_router
from app.api.v1 import database as database_router
from app.api.v1 import documents as documents_router

from app.api.v1 import events as events_router
from app.api.v1 import financial as financial_router
from app.api.v1 import guard as guard_router

from app.api.v1 import health as health_router
from app.api.v1 import invoices as invoices_router
from app.api.v1 import knowledge as knowledge_router
from app.api.v1 import rag_workspace as rag_router

from app.api.v1 import refund_intelligence as refund_intelligence_router
from app.api.v1 import reconciliation as reconciliation_router
from app.api.v1 import reports as reports_router
from app.api.v1 import settlement_explorer as settlement_explorer_router
from app.api.v1 import settings as settings_router

from app.api.v1 import simulation as simulation_router
from app.api.v1 import tax_compliance as tax_compliance_router
from app.api.v1 import tax_intelligence as tax_intelligence_router
from app.api.v1 import transaction_intelligence as transaction_intelligence_router

router = APIRouter(prefix="/api/v1", dependencies=[Depends(enforce_request_access)])
router.include_router(auth_router)
router.include_router(team_router)
router.include_router(security_router)
router.include_router(health_router.router)

router.include_router(database_router.router)
router.include_router(documents_router.router)

router.include_router(dashboard_router.router)
router.include_router(simulation_router.router)
router.include_router(refund_intelligence_router.alias_router)
router.include_router(refund_intelligence_router.router)
router.include_router(settlement_explorer_router.router)
router.include_router(transaction_intelligence_router.router)
router.include_router(tax_intelligence_router.router)
router.include_router(reconciliation_router.router)
router.include_router(reports_router.router)
router.include_router(alerts_router.router)
router.include_router(ai_router.router)
router.include_router(assistant_router.router)
router.include_router(knowledge_router.router)
router.include_router(rag_router.router)
router.include_router(anomalies_router.router)
router.include_router(tax_compliance_router.router)

router.include_router(tax_compliance_router.alias_router)
router.include_router(settings_router.router)
router.include_router(invoices_router.router)
router.include_router(financial_router.router)

router.include_router(events_router.router)
router.include_router(guard_router.router)



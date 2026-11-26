from fastapi import APIRouter

from app.api.routes import (
    audit,
    auth,
    boms,
    dashboard,
    dispatches,
    inventory,
    invoices,
    masters,
    orders,
    payments,
    production,
    purchases,
    reports,
    settings,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(masters.router)
api_router.include_router(inventory.router)
api_router.include_router(purchases.router)
api_router.include_router(boms.router)
api_router.include_router(production.router)
api_router.include_router(orders.router)
api_router.include_router(invoices.router)
api_router.include_router(dispatches.router)
api_router.include_router(payments.router)
api_router.include_router(reports.router)
api_router.include_router(dashboard.router)
api_router.include_router(audit.router)
api_router.include_router(settings.router)

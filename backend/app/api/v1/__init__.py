from fastapi import APIRouter

from app.api.v1 import auth, capital, customers, dashboard, loans, payments, reports

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(dashboard.router)
api_router.include_router(customers.router)
api_router.include_router(loans.router)
api_router.include_router(payments.router)
api_router.include_router(capital.router)
api_router.include_router(reports.router)

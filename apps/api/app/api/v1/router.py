from fastapi import APIRouter

from app.api.v1.routers import (
    admin,
    attendance,
    auth,
    completed_work,
    customers,
    dashboard,
    employees,
    follow_ups,
    imports,
    leads,
    petrol,
    pipeline,
    reports,
    travel,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(dashboard.router)
api_router.include_router(employees.router)
api_router.include_router(customers.router)
api_router.include_router(leads.router)
api_router.include_router(follow_ups.router)
api_router.include_router(pipeline.router)
api_router.include_router(attendance.router)
api_router.include_router(travel.router)
api_router.include_router(petrol.router)
api_router.include_router(completed_work.router)
api_router.include_router(imports.router)
api_router.include_router(reports.router)
api_router.include_router(admin.router)

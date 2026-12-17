from fastapi import APIRouter

from app.api import (
    assignments, attachments, audit, auth, customization, development, evaluations, improvements, insights, notifications, reference,
    roles, scenarios, srs, system, users, workflow,
)

api_router = APIRouter(prefix="/api")
for module in (system, auth, users, roles, notifications, audit, reference, scenarios, attachments, assignments, workflow,
               evaluations, improvements, insights, customization, development, srs):
    api_router.include_router(module.router)

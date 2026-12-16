from fastapi import APIRouter

from app.api import (
    assignments, attachments, audit, auth, evaluations, improvements, notifications, reference, roles, scenarios,
    system, users, workflow,
)

api_router = APIRouter(prefix="/api")
for module in (system, auth, users, roles, notifications, audit, reference, scenarios, attachments, assignments, workflow,
               evaluations, improvements):
    api_router.include_router(module.router)

from fastapi import APIRouter

from app.api import attachments, audit, auth, notifications, reference, roles, scenarios, system, users

api_router = APIRouter(prefix="/api")
for module in (system, auth, users, roles, notifications, audit, reference, scenarios, attachments):
    api_router.include_router(module.router)

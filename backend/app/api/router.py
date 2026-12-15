from fastapi import APIRouter

from app.api import audit, auth, notifications, roles, system, users

api_router = APIRouter(prefix="/api")
for module in (system, auth, users, roles, notifications, audit):
    api_router.include_router(module.router)

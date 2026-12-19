from fastapi import APIRouter

from app.api import (
    assignments, attachments, audit, auth, changes, customization, development, evaluations, improvements, insights, notifications, reference,
    roles, scenarios, srs, system, tna, users, workflow,
)

api_router = APIRouter(prefix="/api")
for module in (system, auth, users, roles, notifications, audit, reference, scenarios, attachments, assignments, workflow,
               evaluations, improvements, insights, customization, development, srs, changes):
    api_router.include_router(module.router)
api_router.include_router(srs.settings_router)  # 2.1.0: SRS cover / approval page texts
api_router.include_router(tna.router)  # 2.1.0: training needs analysis document

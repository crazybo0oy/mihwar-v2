"""Import all models so Alembic autogenerate and relationships see them."""
from app.models.base import Base  # noqa: F401
from app.models.identity import LoginAttempt, Permission, Role, RolePermission, User, UserRole, UserSession  # noqa: F401
from app.models.organization import Department, ReferenceData  # noqa: F401
from app.models.system import AuditLog, Notification, SystemSetting  # noqa: F401

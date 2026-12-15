"""In-app notifications."""
from sqlalchemy.orm import Session

from app.models.system import Notification


def notify(db: Session, user_id, type_code: str, title: str, body: str | None = None,
           link: str | None = None, entity_type: str | None = None, entity_id=None) -> Notification:
    n = Notification(
        user_id=user_id, type_code=type_code, title=title, body=body, link=link,
        entity_type=entity_type, entity_id=str(entity_id) if entity_id else None,
    )
    db.add(n)
    return n

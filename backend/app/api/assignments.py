"""Assignments (توزيع التكليفات) and "My tasks"."""
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import NotFound
from app.models.identity import User
from app.models.scenario import Scenario
from app.models.workflow import Assignment
from app.schemas.workflow import AssignmentCreate, AssignmentOwnUpdate, AssignmentUpdate
from app.security.deps import CurrentUser, require_permission
from app.security.sessions import client_ip
from app.services import workflow as svc

router = APIRouter(prefix="/assignments", tags=["التكليفات والمهام"])
MANAGE = "assignments.manage"


def _out(db: Session, a: Assignment) -> dict:
    return svc.assignment_out(db, a, db.get(Scenario, a.scenario_id), db.get(User, a.assignee_id),
                              db.get(User, a.created_by) if a.created_by else None, svc.today_local())


@router.get("", summary="جميع التكليفات")
def list_all(assignee_id: UUID | None = None, scenario_id: UUID | None = None,
             status: str | None = Query(None, pattern="^(new|in_progress|submitted|returned|completed|cancelled)$"),
             view: str | None = Query(None, pattern="^(open|overdue|done)$"), q: str | None = Query(None, max_length=200),
             sort: str = Query("due_date", pattern="^(due_date|-created_at|assignment_no)$"),
             page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
             _: CurrentUser = Depends(require_permission(MANAGE)), db: Session = Depends(get_db)):
    svc.run_due_notifications(db)
    items, total = svc.list_assignments(db, assignee_id=assignee_id, scenario_id=scenario_id, status=status, view=view,
                                        q=q, page=page, page_size=page_size, sort=sort)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/mine", summary="مهامي")
def mine(view: str = Query("open", pattern="^(open|overdue|done|all)$"), page: int = Query(1, ge=1),
         page_size: int = Query(50, ge=1, le=100),
         cu: CurrentUser = Depends(require_permission("assignments.view_own", MANAGE)), db: Session = Depends(get_db)):
    svc.run_due_notifications(db)
    items, total = svc.list_assignments(db, assignee_id=cu.id, view=None if view == "all" else view,
                                        page=page, page_size=page_size)
    counts = {v: svc.list_assignments(db, assignee_id=cu.id, view=v, page_size=1)[1] for v in ("open", "overdue", "done")}
    return {"items": items, "total": total, "page": page, "page_size": page_size, "counts": counts}


@router.get("/team", summary="متابعة إنجاز الموظفين")
def team(_: CurrentUser = Depends(require_permission(MANAGE)), db: Session = Depends(get_db)):
    return svc.team_progress(db)


@router.get("/assignees", summary="الموظفون المتاحون للتكليف")
def assignees(_: CurrentUser = Depends(require_permission(MANAGE)), db: Session = Depends(get_db)):
    users = svc.users_with(db, "scenarios.view_all", "scenarios.view_assigned")
    out = []
    for u in sorted(users, key=lambda x: x.full_name):
        perms = svc.user_permissions(db, u.id)
        sections = [s for s, req in svc.SECTION_REQUIRES.items() if perms & set(req)]
        out.append({"id": str(u.id), "full_name": u.full_name, "username": u.username, "is_demo": u.is_demo,
                    "roles": [r.name_ar for r in u.roles], "sections": sections})
    return out


@router.post("", status_code=201, summary="توزيع تكليف")
def create(data: AssignmentCreate, request: Request, cu: CurrentUser = Depends(require_permission(MANAGE)),
           db: Session = Depends(get_db)):
    return _out(db, svc.create_assignment(db, data, cu, client_ip(request)))


def _get(db: Session, assignment_id: UUID) -> Assignment:
    a = db.get(Assignment, assignment_id)
    if a is None or a.archived_at is not None:
        raise NotFound("التكليف غير موجود.")
    return a


@router.put("/{assignment_id}", summary="تعديل تكليف أو إلغاؤه")
def update(assignment_id: UUID, data: AssignmentUpdate, request: Request,
           cu: CurrentUser = Depends(require_permission(MANAGE)), db: Session = Depends(get_db)):
    return _out(db, svc.update_assignment(db, _get(db, assignment_id), data, cu, client_ip(request)))


@router.put("/{assignment_id}/mine", summary="ملاحظات الموظف على تكليفه")
def update_mine(assignment_id: UUID, data: AssignmentOwnUpdate, request: Request,
                cu: CurrentUser = Depends(require_permission("assignments.view_own", MANAGE)),
                db: Session = Depends(get_db)):
    return _out(db, svc.update_own(db, _get(db, assignment_id), data, cu, client_ip(request)))

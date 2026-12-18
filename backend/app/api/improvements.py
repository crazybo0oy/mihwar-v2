"""Gaps, improvement opportunities and final recommendations (tab 9 and the improvements module)."""
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.scenario import Scenario
from app.schemas.evaluation import (
    GapIn, GapUpdate, OpportunityIn, OpportunityUpdate, RecommendationIn, VersionIn,
)
from app.security.deps import CurrentUser, require_permission
from app.security.sessions import client_ip
from app.services import access
from app.services import improvements as svc

router = APIRouter(tags=["الفجوات وفرص التحسين"])
VIEW = ("scenarios.view_all", "scenarios.view_assigned")
MANAGE = "improvements.manage"
CHANGES = "changes.manage"  # 2.0.0-b4: opportunities = change & improvement requests


def _scenario(db: Session, cu: CurrentUser, scenario_id: UUID) -> Scenario:
    s = db.get(Scenario, scenario_id)
    access.ensure_view(cu, s)
    return s


def _card(db, s, cu):
    return svc.scenario_improvements(db, s, cu)


@router.get("/scenarios/{scenario_id}/improvements", summary="فجوات السيناريو وفرص تحسينه وتوصيته النهائية")
def scenario_improvements(scenario_id: UUID, cu: CurrentUser = Depends(require_permission(*VIEW)),
                          db: Session = Depends(get_db)):
    return _card(db, _scenario(db, cu, scenario_id), cu)


@router.post("/scenarios/{scenario_id}/gaps", status_code=201, summary="إضافة فجوة")
def add_gap(scenario_id: UUID, data: GapIn, request: Request, cu: CurrentUser = Depends(require_permission(MANAGE)),
            db: Session = Depends(get_db)):
    s = _scenario(db, cu, scenario_id)
    svc.add_gap(db, s, data, cu, client_ip(request))
    return _card(db, s, cu)


@router.put("/scenarios/{scenario_id}/gaps/{gap_id}", summary="تعديل فجوة")
def update_gap(scenario_id: UUID, gap_id: UUID, data: GapUpdate, request: Request,
               cu: CurrentUser = Depends(require_permission(MANAGE)), db: Session = Depends(get_db)):
    s = _scenario(db, cu, scenario_id)
    svc.update_gap(db, s, gap_id, data, cu, client_ip(request))
    return _card(db, s, cu)


@router.post("/scenarios/{scenario_id}/gaps/{gap_id}/archive", summary="حذف فجوة (منطقي)")
def archive_gap(scenario_id: UUID, gap_id: UUID, data: VersionIn, request: Request,
                cu: CurrentUser = Depends(require_permission(MANAGE)), db: Session = Depends(get_db)):
    s = _scenario(db, cu, scenario_id)
    svc.archive_gap(db, s, gap_id, data.version, cu, client_ip(request))
    return _card(db, s, cu)


@router.post("/scenarios/{scenario_id}/opportunities", status_code=201, summary="إضافة فرصة تحسين")
def add_opportunity(scenario_id: UUID, data: OpportunityIn, request: Request,
                    cu: CurrentUser = Depends(require_permission(CHANGES)), db: Session = Depends(get_db)):
    s = _scenario(db, cu, scenario_id)
    svc.add_opportunity(db, s, data, cu, client_ip(request))
    return _card(db, s, cu)


@router.put("/scenarios/{scenario_id}/opportunities/{opp_id}", summary="تعديل فرصة تحسين")
def update_opportunity(scenario_id: UUID, opp_id: UUID, data: OpportunityUpdate, request: Request,
                       cu: CurrentUser = Depends(require_permission(CHANGES)), db: Session = Depends(get_db)):
    s = _scenario(db, cu, scenario_id)
    svc.update_opportunity(db, s, opp_id, data, cu, client_ip(request))
    return _card(db, s, cu)


@router.post("/scenarios/{scenario_id}/opportunities/{opp_id}/archive", summary="حذف فرصة تحسين (منطقي)")
def archive_opportunity(scenario_id: UUID, opp_id: UUID, data: VersionIn, request: Request,
                        cu: CurrentUser = Depends(require_permission(CHANGES)), db: Session = Depends(get_db)):
    s = _scenario(db, cu, scenario_id)
    svc.archive_opportunity(db, s, opp_id, data.version, cu, client_ip(request))
    return _card(db, s, cu)


@router.put("/scenarios/{scenario_id}/recommendation", summary="تسجيل التوصية النهائية وأولوية التطوير")
def set_recommendation(scenario_id: UUID, data: RecommendationIn, request: Request,
                       cu: CurrentUser = Depends(require_permission(MANAGE)), db: Session = Depends(get_db)):
    s = _scenario(db, cu, scenario_id)
    svc.set_recommendation(db, s, data, cu, client_ip(request))
    return _card(db, s, cu)


@router.get("/improvements/opportunities", summary="فرص التحسين لكل السيناريوهات")
def list_opportunities(q: str | None = Query(None, max_length=200), priority_id: UUID | None = None,
                       status: str | None = Query(None, max_length=20), gap_type_id: UUID | None = None,
                       view: str | None = Query(None, pattern="^(open|overdue|urgent)$"),
                       sort: str = Query("priority", max_length=30),
                       page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                       source: str | None = Query(None, pattern="^(evaluation|requesting_entity|internal)$"),
                       change_size: str | None = Query(None, pattern="^(minor|major)$"),
                       change_type: str | None = Query(None, max_length=25), entity_id: UUID | None = None,
                       cu: CurrentUser = Depends(require_permission(*VIEW)), db: Session = Depends(get_db)):
    return svc.list_opportunities(db, cu, q=q, priority_id=priority_id, status=status, gap_type_id=gap_type_id,
                                  view=view, sort=sort, page=page, page_size=page_size, source=source,
                                  change_size=change_size, change_type=change_type, entity_id=entity_id)


@router.get("/improvements/gaps", summary="الفجوات لكل السيناريوهات")
def list_gaps(q: str | None = Query(None, max_length=200), gap_type_id: UUID | None = None,
              severity: str | None = Query(None, pattern="^(critical|high|medium|low)$"),
              page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
              cu: CurrentUser = Depends(require_permission(*VIEW)), db: Session = Depends(get_db)):
    return svc.list_gaps(db, cu, q=q, gap_type_id=gap_type_id, severity=severity, page=page, page_size=page_size)


@router.get("/improvements/recommendations", summary="التوصيات النهائية وأولويات التطوير")
def list_recommendations(q: str | None = Query(None, max_length=200),
                         recommendation: str | None = Query(None, max_length=20), priority_id: UUID | None = None,
                         page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                         cu: CurrentUser = Depends(require_permission(*VIEW)), db: Session = Depends(get_db)):
    return svc.list_recommendations(db, cu, q=q, recommendation=recommendation, priority_id=priority_id,
                                    page=page, page_size=page_size)

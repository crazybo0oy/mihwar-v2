from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.models.identity import User
from app.schemas.auth import ChangePasswordIn, LanguageIn, LoginIn, MeOut, RoleBrief
from app.schemas.common import Message
from app.security.deps import CurrentUser, _load_permissions, get_current_user_any
from app.security.sessions import clear_session_cookies, set_session_cookies
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["المصادقة"])


def _me(cu: CurrentUser) -> MeOut:
    u = cu.user
    return MeOut(
        id=u.id, username=u.username, full_name=u.full_name, email=u.email, job_title=u.job_title,
        department_name=u.department.name_ar if u.department else None,
        roles=[RoleBrief(code=r.code, name_ar=r.name_ar, name_en=r.name_en) for r in u.roles if r.archived_at is None],
        permissions=sorted(cu.permissions), must_change_password=u.must_change_password,
        last_login_at=u.last_login_at, session_idle_minutes=get_settings().session_idle_minutes,
        csrf_token=cu.session.csrf_token, preferred_language=u.preferred_language or "ar",
    )


@router.post("/login", response_model=MeOut, summary="تسجيل الدخول")
def login(data: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    user, sess, token = auth_service.login(db, request, data.username, data.password)
    set_session_cookies(response, token, sess.csrf_token)
    return _me(_load_permissions(user, sess))


@router.post("/logout", response_model=Message, summary="تسجيل الخروج")
def logout(request: Request, response: Response, cu: CurrentUser = Depends(get_current_user_any),
           db: Session = Depends(get_db)):
    auth_service.logout(db, request, cu.user, cu.session)
    clear_session_cookies(response)
    return Message(message="تم تسجيل الخروج.")


@router.get("/me", response_model=MeOut, summary="بيانات المستخدم الحالي")
def me(cu: CurrentUser = Depends(get_current_user_any)):
    return _me(cu)


@router.post("/change-password", response_model=Message, summary="تغيير كلمة المرور")
def change_password(data: ChangePasswordIn, request: Request, cu: CurrentUser = Depends(get_current_user_any),
                    db: Session = Depends(get_db)):
    auth_service.change_password(db, request, cu.user, cu.session, data.current_password, data.new_password)
    return Message(message="تم تغيير كلمة المرور بنجاح.")


@router.put("/language", response_model=MeOut, summary="لغة واجهة المستخدم الحالي")
def set_language(data: LanguageIn, cu: CurrentUser = Depends(get_current_user_any), db: Session = Depends(get_db)):
    """Personal preference: Arabic (RTL, default) or English (LTR). Does not bump the record version,
    so an administrator editing this user at the same time does not get a conflict."""
    db.execute(update(User).where(User.id == cu.user.id).values(preferred_language=data.language)
               .execution_options(synchronize_session=False))
    db.commit()
    db.refresh(cu.user)
    return _me(cu)

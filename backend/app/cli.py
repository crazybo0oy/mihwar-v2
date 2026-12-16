"""MIHWAR command line tools.

Usage (inside backend/ or the backend container):
  python -m app.cli bootstrap                    # sync roles/permissions/settings; create first admin if none
  python -m app.cli create-admin USERNAME        # create an extra administrator (password prompted)
  python -m app.cli reset-password USERNAME      # set a temporary password (prompted) and unlock
  python -m app.cli seed-demo [--password P]     # create flagged demo accounts (random password if omitted)
  python -m app.cli remove-demo                  # archive all demo records, real data untouched
  python -m app.cli notify-due                   # send due-soon / overdue assignment notifications now
  python -m app.cli load-export FILE.zip         # load a full export into an EMPTY database (migration)
"""
import argparse
import getpass
import sys

from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.models.base import utcnow
from app.models.identity import Role, User, UserRole
from app.security.passwords import hash_password, password_policy_errors
from app.security.sessions import revoke_user_sessions
from app.services import audit
from app.services.bootstrap import bootstrap
from app.services.demo import remove_demo, seed_demo


def _ask_password(username: str) -> str:
    pw = getpass.getpass("كلمة المرور / Password: ")
    if pw != getpass.getpass("تأكيد كلمة المرور / Confirm: "):
        sys.exit("Passwords do not match.")
    errors = password_policy_errors(pw, username)
    if errors:
        sys.exit(" ".join(errors))
    return pw


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="mihwar")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("bootstrap")
    p = sub.add_parser("create-admin")
    p.add_argument("username")
    p.add_argument("--full-name", default="مدير النظام")
    p = sub.add_parser("reset-password")
    p.add_argument("username")
    p = sub.add_parser("seed-demo")
    p.add_argument("--password", help="Demo password (random if omitted)")
    p.add_argument("--force", action="store_true", help="Allow in production environment")
    sub.add_parser("remove-demo")
    sub.add_parser("notify-due")
    p = sub.add_parser("load-export")
    p.add_argument("file")
    args = parser.parse_args(argv)

    db = get_session_factory()()
    try:
        if args.cmd == "bootstrap":
            admin = bootstrap(db)
            print(f"Bootstrap complete.{' Initial administrator created: ' + admin if admin else ''}")
        elif args.cmd == "create-admin":
            uname = args.username.strip().lower()
            if db.scalar(select(User).where(User.username == uname)):
                sys.exit("Username already exists.")
            pw = _ask_password(uname)
            u = User(username=uname, full_name=args.full_name, password_hash=hash_password(pw), must_change_password=True)
            db.add(u)
            db.flush()
            db.add(UserRole(user_id=u.id, role_id=db.scalar(select(Role.id).where(Role.code == "admin"))))
            audit.record(db, "create", username="cli", entity_type="user", entity_id=u.id, entity_label=u.full_name)
            db.commit()
            print(f"Administrator {uname} created (must change password at first login).")
        elif args.cmd == "reset-password":
            u = db.scalar(select(User).where(User.username == args.username.strip().lower()))
            if u is None:
                sys.exit("User not found.")
            u.password_hash = hash_password(_ask_password(u.username))
            u.password_changed_at, u.must_change_password = utcnow(), True
            u.failed_login_count, u.locked_until = 0, None
            revoke_user_sessions(db, u.id, "password_reset")
            audit.record(db, "password_reset", username="cli", entity_type="user", entity_id=u.id, entity_label=u.full_name)
            db.commit()
            print("Password reset; user must change it at next login.")
        elif args.cmd == "seed-demo":
            if get_settings().is_production and not args.force:
                sys.exit("Refusing to seed demo accounts in production (use --force deliberately).")
            users, pw = seed_demo(db, args.password)
            print("Demo accounts (flagged is_demo):", ", ".join(users))
            if not args.password:
                print("Generated demo password (shown once):", pw)
        elif args.cmd == "remove-demo":
            print("Archived demo records:", remove_demo(db))
        elif args.cmd == "notify-due":
            from app.services.workflow import run_due_notifications
            print("Due-date notifications:", run_due_notifications(db, force=True))
        elif args.cmd == "load-export":
            from app.services.data_load import load_zip
            with open(args.file, "rb") as fh:
                result = load_zip(db, fh.read())
            print("Loaded:", result)
            print("Passwords are not exported: set them with reset-password for each user who needs access.")
    finally:
        db.close()


if __name__ == "__main__":
    main()

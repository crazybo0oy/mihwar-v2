"""Password hashing (Argon2id) and policy."""
import re

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.config import get_settings

# argon2-cffi defaults follow RFC 9106 low-memory profile and use Argon2id.
_hasher = PasswordHasher()

# Used to equalize timing when the user does not exist.
_DUMMY_HASH = _hasher.hash("mihwar-timing-equalizer")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str | None, password: str) -> bool:
    try:
        return _hasher.verify(password_hash or _DUMMY_HASH, password) and password_hash is not None
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    try:
        return _hasher.check_needs_rehash(password_hash)
    except InvalidHashError:
        return True


def password_policy_errors(password: str, username: str | None = None) -> list[str]:
    s = get_settings()
    errors = []
    if len(password) < s.password_min_length:
        errors.append(f"يجب ألا تقل كلمة المرور عن {s.password_min_length} أحرف.")
    if len(password) > 128:
        errors.append("يجب ألا تزيد كلمة المرور عن 128 حرفا.")
    if not re.search(r"[A-Za-z؀-ۿ]", password):
        errors.append("يجب أن تحتوي كلمة المرور على حرف واحد على الأقل.")
    if not re.search(r"\d", password):
        errors.append("يجب أن تحتوي كلمة المرور على رقم واحد على الأقل.")
    if username and username.lower() in password.lower():
        errors.append("يجب ألا تحتوي كلمة المرور على اسم المستخدم.")
    return errors

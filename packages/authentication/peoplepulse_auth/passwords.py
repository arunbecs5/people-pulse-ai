import bcrypt

from peoplepulse_common.errors import AppError


def validate_password(password: str) -> None:
    if not isinstance(password, str) or len(password) < 10 or len(password) > 72:
        raise AppError("validation_error", "Password must be 10 to 72 characters", 422)
    if not any(character.isalpha() for character in password) or not any(character.isdigit() for character in password):
        raise AppError("validation_error", "Password must include a letter and a number", 422)


def hash_password(password: str) -> str:
    validate_password(password)
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    if not password or not password_hash:
        return False
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False

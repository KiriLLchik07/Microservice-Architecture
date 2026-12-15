import hashlib
import secrets


def password(value: str, salt: str) -> str:
    """Вычисляет хеш пароля с солью."""
    return hashlib.pbkdf2_hmac("sha256", value.encode(), salt.encode(), 600000).hex()


def password_hash(value: str) -> str:
    """Генерирует соль и возвращает её вместе с хешем пароля."""
    salt = secrets.token_hex(16)
    return salt + "." + password(value, salt)

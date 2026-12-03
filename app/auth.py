"""Модуль регистрации и авторизации пользователей."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import sqlite3

from app.db import Database


def hash_password(password: str, salt: str | None = None) -> str:
    """Хеширует пароль алгоритмом PBKDF2-HMAC-SHA256 с солью."""
    salt_value = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt_value.encode("utf-8"),
        100_000,
    ).hex()
    return f"{salt_value}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Проверяет соответствие пароля сохраненному хешу."""
    if "$" not in stored_hash:
        return False
    salt_value, _ = stored_hash.split("$", 1)
    candidate = hash_password(password, salt=salt_value)
    return hmac.compare_digest(candidate, stored_hash)


def validate_credentials(login: str, password: str) -> tuple[str, str]:
    """Проверяет корректность логина и пароля перед регистрацией или входом."""
    clean_login = login.strip()
    if len(clean_login) < 3:
        raise ValueError("Логин должен содержать не менее 3 символов.")
    if " " in clean_login:
        raise ValueError("Логин не должен содержать пробелы.")
    if not password or len(password) < 4:
        raise ValueError("Пароль должен содержать не менее 4 символов.")
    return clean_login, password


class AuthService:
    """Сервис регистрации и аутентификации пользователей."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def register(self, login: str, password: str) -> dict:
        """Регистрирует нового пользователя и возвращает его профиль."""
        clean_login, clean_password = validate_credentials(login, password)
        password_hash = hash_password(clean_password)
        try:
            with self.db.connect() as conn:
                cursor = conn.execute(
                    "INSERT INTO users (login, password_hash) VALUES (?, ?)",
                    (clean_login, password_hash),
                )
                conn.commit()
                return {"id": cursor.lastrowid, "login": clean_login}
        except sqlite3.IntegrityError as exc:
            raise ValueError(
                f"Пользователь с логином «{clean_login}» уже существует."
            ) from exc

    def authenticate(self, login: str, password: str) -> dict:
        """Проверяет учетные данные и возвращает данные пользователя."""
        clean_login = login.strip()
        if not clean_login or not password:
            raise ValueError("Введите логин и пароль.")

        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT id, login, password_hash FROM users WHERE login = ?",
                (clean_login,),
            ).fetchone()

        if row is None or not verify_password(password, row["password_hash"]):
            raise ValueError("Неверный логин или пароль.")

        return {"id": row["id"], "login": row["login"]}

"""Схемы ручек входа, регистрации и управления ролями.

Поля совпадают с типами User, AuthResponse, RegisterBody, LoginBody
и RoleChange из frontend/src/api/types.ts.
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models import UserRole


class User(BaseModel):
    """Пользователь в ответах API. Хеша пароля здесь нет и быть не должно."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    display_name: str
    role: UserRole
    pd_consent_at: datetime
    """Когда пользователь согласился на обработку персональных данных."""


class AuthResponse(BaseModel):
    """Ответ входа и регистрации: токен и сам пользователь."""

    access_token: str
    """Присылать в заголовке Authorization: Bearer <access_token>."""
    user: User


class RegisterBody(BaseModel):
    """Тело регистрации.

    Длину пароля, формат почты и согласие проверяет ручка, а не схема:
    так ошибка приходит одной понятной строкой в detail, как у остальных ручек.
    """

    email: str
    password: str
    display_name: str
    pd_consent: bool = False
    """Галочка согласия на обработку персональных данных. Принимается только true."""


class LoginBody(BaseModel):
    """Тело входа."""

    email: str
    password: str


class RoleChange(BaseModel):
    """Тело смены роли."""

    role: UserRole

"""Регистрация, вход и свой аккаунт.

Хеш пароля, токены и проверка входа — в app/auth.py, здесь только ручки.
Пароль не попадает ни в ответы, ни в логи: в базу пишется только хеш.
"""

import re
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app import models
from app.auth import (
    MAX_PASSWORD_BYTES,
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.database import get_db
from app.schemas.auth import AuthResponse, LoginBody, RegisterBody, User

router = APIRouter(prefix="/api/auth", tags=["Вход"])

MIN_PASSWORD_LENGTH = 8
MAX_EMAIL_LENGTH = 254  # как у users.email
MAX_DISPLAY_NAME_LENGTH = 50  # как у users.display_name
# Почту по-настоящему проверит только письмо. Здесь отсекаем очевидные
# опечатки: нет «@», пробел внутри, пустая часть до или после «@».
EMAIL_PATTERN = re.compile(r"[^@\s]+@[^@\s]+")
EMAIL_TAKEN = "Эта почта уже зарегистрирована"
WRONG_CREDENTIALS = "Почта или пароль не подходят"


def normalize_email(email: str) -> str:
    """Почта в том виде, в котором она лежит в базе: без пробелов, в нижнем регистре."""
    return email.strip().lower()


def registration_problem(body: RegisterBody) -> str | None:
    """Что не так с данными регистрации. None — всё в порядке."""
    email = normalize_email(body.email)
    display_name = body.display_name.strip()
    if not body.pd_consent:
        return "Нужно согласие на обработку персональных данных"
    if len(email) > MAX_EMAIL_LENGTH or not EMAIL_PATTERN.fullmatch(email):
        return "Укажите почту в виде name@example.com"
    if not 0 < len(display_name) <= MAX_DISPLAY_NAME_LENGTH:
        return f"Имя — от 1 до {MAX_DISPLAY_NAME_LENGTH} символов"
    if len(body.password) < MIN_PASSWORD_LENGTH:
        return f"Пароль — не короче {MIN_PASSWORD_LENGTH} символов"
    # bcrypt учитывает только первые 72 байта, а русская буква — это 2 байта.
    if len(body.password.encode()) > MAX_PASSWORD_BYTES:
        return (
            f"Пароль слишком длинный: не больше {MAX_PASSWORD_BYTES} латинских "
            f"символов или {MAX_PASSWORD_BYTES // 2} русских букв"
        )
    return None


def auth_response(user: models.User) -> AuthResponse:
    return AuthResponse(
        access_token=create_access_token(user_id=user.id),
        user=User.model_validate(user),
    )


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(
    body: RegisterBody, db: AsyncSession = Depends(get_db)
) -> AuthResponse:
    """Регистрация зрителя. Без согласия на обработку ПД аккаунт не создаётся."""
    problem = registration_problem(body)
    if problem is not None:
        raise HTTPException(status_code=422, detail=problem)
    email = normalize_email(body.email)
    if await db.scalar(select(models.User.id).where(models.User.email == email)):
        raise HTTPException(status_code=409, detail=EMAIL_TAKEN)
    user = models.User(
        email=email,
        display_name=body.display_name.strip(),
        password_hash=hash_password(body.password),
        role=models.UserRole.VIEWER,
        pd_consent_at=datetime.now(tz=UTC),
    )
    db.add(user)
    try:
        await db.commit()
    except IntegrityError:
        # Два одновременных запроса с одной почтой: проверку выше прошли оба,
        # уникальность в базе пропустила только первый.
        raise HTTPException(status_code=409, detail=EMAIL_TAKEN)
    return auth_response(user)


@router.post("/login")
async def login(body: LoginBody, db: AsyncSession = Depends(get_db)) -> AuthResponse:
    """Вход по почте и паролю.

    Ответ одинаковый и для чужой почты, и для неверного пароля:
    так по ответу нельзя узнать, кто зарегистрирован.
    """
    user = await db.scalar(
        select(models.User).where(models.User.email == normalize_email(body.email))
    )
    if user is None or not verify_password(
        password=body.password, password_hash=user.password_hash
    ):
        raise HTTPException(status_code=401, detail=WRONG_CREDENTIALS)
    return auth_response(user)


@router.get("/me")
async def get_me(user: models.User = Depends(get_current_user)) -> User:
    """Кто я. Без токена или с просроченным — 401."""
    return User.model_validate(user)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
async def delete_me(
    user: models.User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Удалить свой аккаунт — это отзыв согласия на обработку ПД.

    Фэнтези-команды, составы, лиги и голоса пользователя удаляет база
    каскадом (ondelete="CASCADE" у всех ссылок на users).
    """
    await db.delete(user)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)

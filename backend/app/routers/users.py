"""Пользователи и роли. Все ручки только для администратора.

Зарегистрироваться можно только зрителем, оператора и администратора
назначает администратор здесь.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app import models
from app.auth import require_role
from app.database import get_db
from app.schemas.auth import RoleChange, User

router = APIRouter(prefix="/api/users", tags=["Пользователи"])


@router.get("")
async def list_users(
    db: AsyncSession = Depends(get_db),
    _admin: models.User = Depends(require_role(models.UserRole.ADMIN)),
) -> list[User]:
    """Все пользователи в порядке регистрации."""
    users = await db.scalars(select(models.User).order_by(models.User.id))
    return [User.model_validate(user) for user in users]


@router.patch("/{user_id}/role")
async def change_role(
    user_id: int,
    body: RoleChange,
    db: AsyncSession = Depends(get_db),
    admin: models.User = Depends(require_role(models.UserRole.ADMIN)),
) -> User:
    """Выдать пользователю роль. Свою роль менять нельзя — 409."""
    # Иначе единственный администратор может случайно лишить себя доступа
    # к админке, и вернуть его можно будет только командой на сервере.
    if user_id == admin.id:
        raise HTTPException(
            status_code=409,
            detail="Свою роль поменять нельзя — попросите другого администратора",
        )
    user = await db.get(models.User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    user.role = body.role
    await db.commit()
    return User.model_validate(user)

"""Перевод ошибок базы в понятные ответы API."""

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession


async def commit_or_409(*, db: AsyncSession, detail: str) -> None:
    """Сохраняет изменения, а нарушение ограничения базы превращает в 409.

    Ручки проверяют конфликты заранее, чтобы ответить точным текстом.
    Этот перехват — на случай, когда два запроса пришли почти одновременно
    и оба прошли проверку: без него пользователь увидел бы 500.
    """
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail=detail)

#!/bin/sh
# Запуск бэкенда на боевом сервере (backend/Dockerfile.prod).
#
# 1. Проверяет ключ подписи токенов: без него вход не работает,
#    а с ключом из .env.example войти может кто угодно.
# 2. Ждёт базу: после перезагрузки сервера она поднимается не мгновенно.
# 3. Накатывает миграции. Делаем это здесь, один раз, а не в каждом
#    воркере: иначе несколько процессов полезли бы менять схему одновременно.
# 4. Запускает uvicorn с BACKEND_WORKERS воркерами.

set -eu

PUBLIC_DEV_SECRET="dev-secret-change-me-on-the-real-server"

if [ -z "${APP_SECRET_KEY:-}" ]; then
    echo "APP_SECRET_KEY не задан. Сгенерируйте: openssl rand -hex 32 и впишите в .env" >&2
    exit 1
fi
if [ "$APP_SECRET_KEY" = "$PUBLIC_DEV_SECRET" ]; then
    echo "APP_SECRET_KEY взят из .env.example, он лежит в публичном репозитории. Задайте свой: openssl rand -hex 32" >&2
    exit 1
fi
if [ "${#APP_SECRET_KEY}" -lt 32 ]; then
    echo "APP_SECRET_KEY короче 32 символов. Сгенерируйте: openssl rand -hex 32" >&2
    exit 1
fi

python - <<'PY'
import asyncio
import sys

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.database import engine

ATTEMPTS = 30
DELAY_SECONDS = 2


async def wait_for_database() -> None:
    for attempt in range(1, ATTEMPTS + 1):
        try:
            async with engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
            await engine.dispose()
            return
        except (OSError, DBAPIError) as error:
            print(f"база пока недоступна ({attempt}/{ATTEMPTS}): {error}", flush=True)
            await asyncio.sleep(DELAY_SECONDS)
    sys.exit("База так и не ответила. Проверьте: docker compose logs postgres")


asyncio.run(wait_for_database())
PY

alembic upgrade head

# --proxy-headers: настоящий адрес клиента и https приходят от Caddy
# в заголовках X-Forwarded-*. Доверять им можно всем, потому что снаружи
# бэкенд недоступен — к нему ходит только Caddy из сети контейнеров.
exec uvicorn app.main:app \
    --host 0.0.0.0 \
    --port 8000 \
    --workers "${BACKEND_WORKERS:-2}" \
    --proxy-headers \
    --forwarded-allow-ips="*"

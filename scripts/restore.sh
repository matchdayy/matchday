#!/bin/sh
# Восстановить базу из бэкапа:
#
#   scripts/restore.sh backups/matchday_2026-11-28.dump
#   scripts/restore.sh backups/matchday_2026-11-28.dump --yes   # без вопроса
#
# Запускать из любой папки на машине, где работает docker compose проекта.
# Все текущие данные базы заменяются данными из бэкапа.
#
# С каким compose-файлом работать, docker compose решает сам: по переменной
# COMPOSE_FILE из окружения или из .env в корне проекта. На боевом сервере
# она уже есть в .env (шаблон .env.prod.example). Явно:
#
#   COMPOSE_FILE=docker-compose.prod.yml scripts/restore.sh backups/....dump
#
# Как работает: на время восстановления останавливается бэкенд, чтобы его
# соединения не держали таблицы. Затем в одной транзакции схема public
# удаляется и создаётся заново из бэкапа. Если что-то пошло не так,
# транзакция откатывается и в базе остаются прежние данные.

set -eu

if [ $# -lt 1 ] || [ ! -f "$1" ]; then
    echo "Использование: scripts/restore.sh <файл бэкапа .dump> [--yes]" >&2
    [ $# -ge 1 ] && echo "Файл не найден: $1" >&2
    exit 1
fi

dump_file=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
cd "$(dirname "$0")/.."

if [ "${2:-}" != "--yes" ]; then
    printf 'Все данные в базе заменятся данными из %s. Продолжить? [y/N] ' "$dump_file"
    read -r answer
    case "$answer" in
        y | Y | yes | да) ;;
        *) echo "Отменено."; exit 1 ;;
    esac
fi

docker compose stop backend
# Бэкенд поднимаем обратно, даже если восстановление упало.
trap 'docker compose start backend' EXIT

docker compose exec -T postgres sh -c '
    set -e
    # Сначала разворачиваем бэкап в SQL целиком: битый или обрезанный файл
    # упадёт здесь, до того как мы что-то удалим из базы.
    pg_restore --no-owner --file=/tmp/restore.sql
    # Вывод SELECT и уведомления о каскадном удалении не нужны, ошибки видны и так.
    PGOPTIONS="--client-min-messages=warning" \
    psql --quiet --output=/dev/null --set=ON_ERROR_STOP=1 --single-transaction \
        --username="$POSTGRES_USER" --dbname="$POSTGRES_DB" \
        --command="DROP SCHEMA public CASCADE" \
        --command="CREATE SCHEMA public" \
        --file=/tmp/restore.sql
    rm -f /tmp/restore.sql
' < "$dump_file"

echo "База восстановлена из $dump_file"

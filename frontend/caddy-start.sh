#!/bin/sh
# Запуск Caddy (frontend/Dockerfile.prod).
#
# Почта для Let's Encrypt необязательна, но строка `email` без значения —
# ошибка в Caddyfile. Поэтому строку пишем в отдельный файл, только если
# ACME_EMAIL задан, а Caddyfile подключает его через import.

set -eu

if [ -z "${DOMAIN:-}" ]; then
    echo "DOMAIN не задан. Впишите в .env домен сайта, например DOMAIN=matchday.example.ru" >&2
    exit 1
fi

mkdir -p /etc/caddy/conf.d
acme_file=/etc/caddy/conf.d/acme-email.caddy

case "${ACME_EMAIL:-}" in
    "") rm -f "$acme_file" ;;
    *[[:space:]]*)
        echo "ACME_EMAIL не должен содержать пробелов: '$ACME_EMAIL'" >&2
        exit 1
        ;;
    *) echo "email $ACME_EMAIL" > "$acme_file" ;;
esac

exec caddy run --config /etc/caddy/Caddyfile --adapter caddyfile

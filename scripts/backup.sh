#!/bin/sh
# Ежедневный бэкап базы. Работает внутри контейнера backup (docker-compose.yml).
#
#   sh /scripts/backup.sh          — раз в час проверяет, есть ли сегодняшний
#                                    бэкап, и делает его, если нет
#   sh /scripts/backup.sh --now    — сделать бэкап прямо сейчас и выйти:
#                                    docker compose exec backup sh /scripts/backup.sh --now
#
# Файлы: /backups/matchday_ГГГГ-ММ-ДД.dump (на хосте — ./backups/), формат
# pg_dump --format=custom, восстанавливается scripts/restore.sh. Хранятся
# BACKUP_KEEP последних файлов, старые удаляются.
#
# Почему проверка раз в час, а не sleep на сутки: после перезапуска
# контейнера бэкап не повторяется, а пропущенный день догоняется в течение часа.

set -eu

BACKUP_DIR=/backups
BACKUP_KEEP=${BACKUP_KEEP:-7}
CHECK_INTERVAL_SECONDS=3600

make_backup() {
    target="$BACKUP_DIR/$1"
    # Пишем во временный файл и переименовываем: если pg_dump упадёт
    # на середине, битый файл не притворится готовым бэкапом.
    pg_dump --format=custom --no-owner --file="$target.partial"
    mv "$target.partial" "$target"
    echo "$(date -u '+%F %T') бэкап готов: $target ($(du -h "$target" | cut -f1))"
    remove_old_backups
}

remove_old_backups() {
    # Имена начинаются с даты, поэтому сортировка по имени — это сортировка по времени.
    ls -1 "$BACKUP_DIR"/matchday_*.dump 2>/dev/null \
        | sort -r \
        | tail -n "+$((BACKUP_KEEP + 1))" \
        | while read -r old; do
            rm -f -- "$old"
            echo "удалён старый бэкап: $old"
        done
}

mkdir -p "$BACKUP_DIR"

if [ "${1:-}" = "--now" ]; then
    make_backup "matchday_$(date -u '+%F_%H%M%S').dump"
    exit 0
fi

echo "бэкап раз в сутки в $BACKUP_DIR, храню последние $BACKUP_KEEP"
while true; do
    today="matchday_$(date -u '+%F').dump"
    if [ ! -f "$BACKUP_DIR/$today" ]; then
        # Ошибка бэкапа (база перезапускается) не должна останавливать
        # контейнер: попробуем снова через час.
        make_backup "$today" || echo "$(date -u '+%F %T') бэкап не удался, повторю через час"
    fi
    sleep "$CHECK_INTERVAL_SECONDS"
done

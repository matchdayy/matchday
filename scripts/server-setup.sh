#!/usr/bin/env bash
# Подготовка чистого сервера Ubuntu 24.04 к запуску «Матчдея»:
#
#   sudo scripts/server-setup.sh                                   # домен впишете в .env сами
#   sudo scripts/server-setup.sh matchday.example.ru               # домен сразу в .env
#   sudo scripts/server-setup.sh matchday.example.ru you@example.ru  # и почта для Let's Encrypt
#
# Что делает:
#   1. ставит Docker Engine и плагин docker compose из официального
#      репозитория Docker (в стандартном репозитории Ubuntu версии старые);
#   2. включает файрвол ufw и открывает только 22 (SSH), 80 и 443;
#   3. создаёт .env из .env.prod.example со случайными POSTGRES_PASSWORD
#      и APP_SECRET_KEY. Секреты на экран не выводятся.
#
# Скрипт можно запускать повторно: установленное не переустанавливается,
# правила ufw не дублируются, существующий .env не трогается.

set -euo pipefail

say() { printf '\n==> %s\n' "$*"; }

if [ "$(id -u)" -ne 0 ]; then
    echo "Запустите через sudo: sudo $0 $*" >&2
    exit 1
fi

if ! grep -q '^ID=ubuntu' /etc/os-release; then
    echo "Скрипт рассчитан на Ubuntu (проверен на 24.04). На другой системе поставьте Docker вручную." >&2
    exit 1
fi

domain="${1:-}"
acme_email="${2:-}"
project_dir="$(cd "$(dirname "$0")/.." && pwd)"
# Пользователь, который вызвал sudo: ему отдаём .env и право запускать docker.
owner="${SUDO_USER:-root}"

install_docker() {
    if command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; then
        say "Docker и docker compose уже установлены: $(docker --version)"
        return
    fi

    say "Ставлю Docker Engine из официального репозитория Docker"
    export DEBIAN_FRONTEND=noninteractive
    apt-get update -q
    apt-get install -y -q ca-certificates curl

    install -m 0755 -d /etc/apt/keyrings
    curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
    chmod a+r /etc/apt/keyrings/docker.asc

    local codename
    codename="$(. /etc/os-release && echo "${UBUNTU_CODENAME:-$VERSION_CODENAME}")"
    echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $codename stable" \
        > /etc/apt/sources.list.d/docker.list

    apt-get update -q
    apt-get install -y -q docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
    systemctl enable --now docker
    docker compose version
}

allow_docker_for_owner() {
    if [ "$owner" = "root" ] || ! getent group docker >/dev/null || id -nG "$owner" | grep -qw docker; then
        return
    fi
    # Группа docker даёт права, равные root. На сервере, которым управляет
    # один администратор, это нормально и избавляет от sudo перед каждой командой.
    usermod -aG docker "$owner"
    say "Пользователь $owner добавлен в группу docker. Перезайдите по SSH, чтобы это заработало."
}

setup_firewall() {
    say "Настраиваю файрвол ufw: открыты 22, 80, 443"
    export DEBIAN_FRONTEND=noninteractive
    command -v ufw >/dev/null 2>&1 || apt-get install -y -q ufw
    # SSH разрешаем до включения ufw, иначе можно отрезать себе доступ к серверу.
    ufw allow 22/tcp
    ufw allow 80/tcp
    # 443 без протокола — и TCP, и UDP: по UDP работает HTTP/3.
    ufw allow 443
    ufw --force enable
    ufw status
}

create_env() {
    local env_file="$project_dir/.env"
    local example="$project_dir/.env.prod.example"

    if [ -f "$env_file" ]; then
        say ".env уже есть, не трогаю его"
        return
    fi

    say "Создаю .env из .env.prod.example со случайными секретами"
    command -v openssl >/dev/null 2>&1 || apt-get install -y -q openssl

    # Секреты передаём через окружение, а не аргументами команды: аргументы
    # видны всем пользователям сервера в списке процессов.
    (
        umask 077
        DB_PASSWORD="$(openssl rand -hex 32)" \
        SECRET_KEY="$(openssl rand -hex 32)" \
        DOMAIN_VALUE="$domain" \
        ACME_EMAIL_VALUE="$acme_email" \
        awk '
            /^POSTGRES_PASSWORD=/ { print "POSTGRES_PASSWORD=" ENVIRON["DB_PASSWORD"]; next }
            /^APP_SECRET_KEY=/    { print "APP_SECRET_KEY=" ENVIRON["SECRET_KEY"]; next }
            /^DOMAIN=/            { print "DOMAIN=" ENVIRON["DOMAIN_VALUE"]; next }
            /^ACME_EMAIL=/        { print "ACME_EMAIL=" ENVIRON["ACME_EMAIL_VALUE"]; next }
            { print }
        ' "$example" > "$env_file"
    )
    chown "$owner": "$env_file"
    echo "Готово: $env_file (права 600, секреты внутри, на экран не выводятся)"
}

check_domain() {
    local current
    current="$(grep -E '^DOMAIN=' "$project_dir/.env" | cut -d= -f2-)"
    if [ -z "$current" ]; then
        say "Впишите домен в $project_dir/.env: строка DOMAIN=, например DOMAIN=matchday.example.ru"
    else
        say "Домен в .env: $current"
    fi
}

install_docker
allow_docker_for_owner
setup_firewall
create_env
check_domain

say "Сервер готов. Дальше:"
cat <<EOF
    cd $project_dir
    docker compose -f docker-compose.prod.yml up -d --build

Подробности — DEPLOY.md, раздел «Боевой сервер».
EOF

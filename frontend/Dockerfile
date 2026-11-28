FROM node:22-alpine

WORKDIR /app

# npm ci ставит строго те версии, что записаны в package-lock.json.
# Благодаря этому сборка у всех в команде одинаковая.
# Копию lock-файла кладём в node_modules — по ней при запуске видно,
# для какой версии зависимостей собрана папка.
COPY package.json package-lock.json ./
RUN npm ci && cp package-lock.json node_modules/.installed-package-lock.json

COPY . .

EXPOSE 5173

# node_modules живут в анонимном томе (docker-compose.yml), и docker compose
# переносит его в новый контейнер даже после --build. Если в package-lock.json
# появились новые пакеты, а в томе — старые, Vite не находит импорты и отдаёт
# пустую страницу. Поэтому при каждом запуске сверяем lock-файл с копией
# в томе и, если они разошлись, доустанавливаем зависимости.
CMD ["sh", "-c", "cmp -s package-lock.json node_modules/.installed-package-lock.json || { echo 'package-lock.json изменился, ставлю зависимости (npm ci)'; npm ci --no-audit --no-fund && cp package-lock.json node_modules/.installed-package-lock.json; } && exec npm run dev -- --host"]

# ============================================================================
# AI AgentHub — образ для развёртывания на Railway (и любом Linux-хосте).
#
# Двухэтапная сборка:
#   1) node:20-alpine собирает фронтенд (React + Vite) в статику frontend/dist;
#   2) python:3.13-slim устанавливает зависимости backend и раздаёт и API,
#      и собранный фронтенд одним процессом Uvicorn.
# ============================================================================

# ---------- 1. Сборка фронтенда ----------
FROM node:20-alpine AS frontend-build

WORKDIR /build

# Сначала только файлы зависимостей — для эффективного кэширования слоёв.
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

COPY frontend/ ./
RUN npm run build

# ---------- 2. Runtime (backend) ----------
FROM python:3.13-slim AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    # Каталог данных на Railway указывает на подключённый том /data.
    AGENTHUB_DATA_DIR=/data

# Шрифт с кириллицей — для генерации PDF на Linux (DejaVu Sans).
RUN apt-get update \
    && apt-get install -y --no-install-recommends fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Зависимости backend (слой кэшируется, пока не меняется requirements.txt).
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

# Исходники backend и собранный фронтенд.
COPY backend/ ./backend/
COPY --from=frontend-build /build/dist ./frontend/dist

# Каталог данных (том Railway монтируется поверх; создаём на случай без тома).
RUN mkdir -p /data

WORKDIR /app/backend

# Railway передаёт порт через переменную окружения PORT.
EXPOSE 8000

CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]

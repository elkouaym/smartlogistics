# syntax=docker/dockerfile:1
# SmartLogistics: one image with the API and the compiled web interface.

# ---- 1. Build the web interface -------------------------------------------------------------
FROM node:22-alpine AS web
WORKDIR /src/frontend
COPY frontend/package.json ./
RUN npm install --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# ---- 2. Runtime -------------------------------------------------------------------------------
FROM python:3.13-slim AS app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app/backend \
    SL_ENV=production \
    SL_DATABASE_PATH=/app/var/smartlogistics.db \
    SL_AUTO_MIGRATE=false
WORKDIR /app

COPY backend/requirements.txt backend/requirements.txt
RUN pip install -r backend/requirements.txt

COPY backend/smartlogistics backend/smartlogistics
COPY database/migrations database/migrations
COPY --from=web /src/frontend/dist frontend/dist
COPY scripts/docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh

RUN useradd --system --uid 10001 --home-dir /app smartlogistics \
    && mkdir -p /app/var \
    && chown smartlogistics /app/var \
    && chmod 755 /usr/local/bin/docker-entrypoint.sh
USER smartlogistics

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=30s \
  CMD python -c "import urllib.request, sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=2).status == 200 else 1)"

ENTRYPOINT ["docker-entrypoint.sh"]
CMD ["gunicorn", "--workers", "2", "--threads", "4", "--bind", "0.0.0.0:8000", "--access-logfile", "-", "smartlogistics:create_app()"]

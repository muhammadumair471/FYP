# Build with the repository root as context.
FROM python:3.13-slim-bookworm AS base
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN apt-get update && apt-get install -y --no-install-recommends tzdata libgomp1 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /srv/backend
COPY backend/requirements.txt .
RUN pip install --no-cache-dir --only-binary=:all: -r requirements.txt && pip check
COPY ai-engine/ /srv/ai-engine/
COPY backend/app/ ./app/
COPY backend/scripts/__init__.py backend/scripts/container.py ./scripts/
RUN python -c "from app.main import app; assert app.openapi()['paths']"
USER 10001:10001
ENTRYPOINT ["python", "-m", "scripts.container"]

FROM base AS migration
COPY backend/alembic.ini .
COPY backend/migrations/ ./migrations/
COPY backend/scripts/database.py backend/scripts/grant_runtime.py backend/scripts/routing_cities.py ./scripts/
CMD ["migrate"]

FROM base AS api
HEALTHCHECK --interval=15s --timeout=6s --start-period=25s --retries=5 CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health/db',timeout=5).close()"]
CMD ["serve"]

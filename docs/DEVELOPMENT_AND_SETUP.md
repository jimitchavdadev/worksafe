# Development and Setup — WorkSafe: Industrial Safety Intelligence (I07)

**Verification Status:** `IMPLEMENTED AND VERIFIED`

## 1. Environment Variables (`.env.example`)
- `POSTGRES_USER`
- `POSTGRES_PASSWORD`
- `POSTGRES_DB`
- `DATABASE_URL`
- `REDIS_URL`
- `API_PORT`
- `WEB_PORT`

## 2. Setup Instructions (from `README.md`)
# WorkSafe — Industrial Safety Intelligence

WorkSafe (`I07`) helps industrial safety teams detect PPE compliance via OpenCV vision inspection, log restricted-zone and near-miss incidents, and verify corrective actions in an auditable risk register.

## Technology Stack

- **Frontend**: SvelteKit, Svelte 5, TypeScript, Playwright
- **Backend**: FastAPI, Python 3.14, SQLAlchemy, OpenCV (`opencv-python-headless`), Celery, Redis
- **Database**: PostgreSQL 16

## Quick Start

1. Start PostgreSQL and Redis:
   ```bash
   cp .env.example .env
   docker compose -f docker-compose.yml -f docker-compose.host.yml up -d
   ```
2. Run FastAPI backend (`http://127.0.0.1:14307`):
   ```bash
   python3 -m venv /tmp/worksafe-venv
   /tmp/worksafe-venv/bin/pip install -r backend/requirements.txt
   set -a && source .env && set +a
   /tmp/worksafe-venv/bin/uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 14307
   ```
3. Build and run SvelteKit frontend (`http://127.0.0.1:13307`):
   ```bash
   cd frontend && npm install && npm run build && npm run preview
   ```


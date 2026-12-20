# System Architecture — WorkSafe: Industrial Safety Intelligence (I07)

**Verification Status:** `IMPLEMENTED AND VERIFIED`

## 1. Architectural Style
WorkSafe: Industrial Safety Intelligence follows a decoupled client-server architecture with a dedicated API backend, persistent datastore(s), and an interactive frontend client.

## 2. High-Level Architecture Diagram
```mermaid
flowchart LR
    User["User / Operator"] --> UI["Frontend Client (@playwright/test, @sveltejs/adapter-auto, @sveltejs/kit)"]
    UI -->|HTTP / JSON| API["Backend Service (celery, fastapi, httpx)"]
    API --> DB["Data Store (postgres:16-alpine, redis:7-alpine)"]
```

## 3. Component Responsibilities
- **Frontend:** Located in `frontend/src/routes/+page.svelte`, handles user workflows, forms, and live API state rendering.
- **Backend API:** Exposes REST/HTTP endpoints (5 detected) and executes domain logic.
- **Database & Infrastructure:** Provisioned via `docker-compose.yml` (postgres:16-alpine, redis:7-alpine).

## 4. Error Handling & Recovery
- Input validation errors return HTTP `400` / `422` JSON responses.
- Database schema initialization is idempotent on startup or migration execution.

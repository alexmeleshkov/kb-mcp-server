# Docker

**Category**: Platform / Containerization
**Website**: https://www.docker.com
**Documentation**: https://docs.docker.com

---

## Overview

Docker is used to containerize the application for consistent local development and deployment. The project includes a `Dockerfile` for the FastAPI backend and a `docker-compose.yml` for local orchestration.

---

## db-chat-nl-master Implementation

**Role**: Local development containerization and deployment packaging.

**Files**:
- `backend/Dockerfile` — FastAPI backend container
- `frontend/Dockerfile` — React SPA multi-stage build → nginx serving
- `docker-compose.yml` — local development orchestration
- `frontend/nginx.conf` — nginx server block for SPA + API proxy

**Backend container** (`backend/Dockerfile`):
- Base: `python:3.11-slim`
- Installs ODBC driver dependencies (`unixodbc-dev`, `msodbcsql18`) for Azure SQL (pytds requires ODBC on some systems)
- Non-root user: `appuser` (uid 1000) — security best practice
- Entry point: `uvicorn app.main:app --host 0.0.0.0 --port 8000`
- `EXPOSE 8000`

**Frontend container** (`frontend/Dockerfile`) — multi-stage:
- Stage 1: `node:20-alpine` — `npm ci` + `npm run build` → `/app/dist`
- Stage 2: `nginx:alpine` — copies `dist/` to `/usr/share/nginx/html`, copies `nginx.conf` to `/etc/nginx/conf.d/default.conf`
- Final image: nginx only — no Node runtime at runtime

**docker-compose.yml services**:
- `backend`: builds `./backend`, port `8000:8000`, reads `./backend/.env`, health-checked via `curl /api/v1/health` every 30s with 3 retries, `restart: unless-stopped`
- `frontend`: builds `./frontend`, port `3000:80`, `depends_on: backend`, `restart: unless-stopped`
- Network: `db-chat-nl-network` custom bridge

**Production note**: Heroku deployment uses `Procfile` (`uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1`) — Docker is local-only. FastAPI serves the React build directly in Heroku via `StaticFiles` mount, not nginx.

---

## Related

**Used in projects**: [[db-chat-nl-master]]
**Technologies often used with**: [[fastapi]], [[heroku]]

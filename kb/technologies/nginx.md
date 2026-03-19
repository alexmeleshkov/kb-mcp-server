# nginx

**Category**: Platform / Web Server / Reverse Proxy
**Website**: https://nginx.org
**Documentation**: https://nginx.org/en/docs

---

## Overview

nginx used as the production web server for the React SPA in Docker deployments. Serves built static assets, proxies `/api` requests to the FastAPI backend container, and handles SPA routing fallback.

---

## db-chat-nl-master Implementation

**Role**: Frontend static file server and API reverse proxy in Docker Compose stack.

**Files**:
- `frontend/nginx.conf` — nginx server block configuration
- `frontend/Dockerfile` — multi-stage build: Node 20 builder → nginx:alpine runtime
- `docker-compose.yml` — orchestrates `backend` (port 8000) and `frontend` (port 80→3000) services

**Multi-stage Docker build** (`frontend/Dockerfile`):
- Stage 1: `node:20-alpine` — runs `npm ci` + `npm run build` → produces `/app/dist`
- Stage 2: `nginx:alpine` — copies `/app/dist` to `/usr/share/nginx/html`, copies `nginx.conf` to `/etc/nginx/conf.d/default.conf`
- Final image serves only built assets — Node/npm not present at runtime

**nginx.conf configuration**:
- Listens on port 80, `root /usr/share/nginx/html`, `index index.html`
- Gzip enabled for: `text/plain`, `text/css`, `application/json`, `application/javascript`, `text/xml`
- `/api` location: `proxy_pass http://backend:8000` — Docker DNS resolves `backend` to the FastAPI container. Sets `X-Real-IP`, `X-Forwarded-For`, `X-Forwarded-Proto` headers.
- `/` location: `try_files $uri $uri/ /index.html` — SPA fallback so React Router routes work on direct URL access
- Static asset caching: `*.js|css|png|jpg|jpeg|gif|ico|svg|woff|woff2` → `expires 1y; Cache-Control: public, immutable`

**docker-compose.yml roles**:
- `backend` service: builds `./backend/Dockerfile`, exposes 8000, reads `.env`, health-checked via `curl /api/v1/health` every 30s
- `frontend` service: builds `./frontend/Dockerfile`, exposes `3000:80`, `depends_on: backend`
- Network: `db-chat-nl-network` (custom named bridge network)

**Production note**: This Docker stack is for local development parity. Production deployment uses Heroku (`Procfile: uvicorn app.main:app ...`) with the frontend built and served as static files by FastAPI directly (via `StaticFiles` mount), not by nginx.

---

## Related

**Used in projects**: [[db-chat-nl-master]]
**Technologies often used with**: [[docker]], [[fastapi]], [[react]]

# Heroku

**Category**: Platform / Deployment
**Website**: https://www.heroku.com
**Documentation**: https://devcenter.heroku.com

---

## Overview

Heroku is the production hosting platform. The project runs on Heroku Standard-2X and has several explicit design decisions driven by Heroku's constraints: the 55-second request timeout, ephemeral filesystem, and SOCKS proxy add-on for Azure SQL access.

---

## db-chat-nl-master Implementation

**Role**: Production deployment target; drives SSE heartbeat design, in-memory DuckDB setting, and SOCKS proxy for Azure SQL.

**Files**:
- `Procfile` — `web: cd backend && uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1`
- `backend/app/services/llm.py` — heartbeat mechanism (`HEARTBEAT_INTERVAL = 15`)
- `backend/app/core/config.py` — `duckdb_in_memory` setting

**Procfile**:
```
web: cd backend && uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1
```
Single worker (`--workers 1`) — DuckDB file-based mode is not safe with multiple workers sharing the same file.

**55-Second Timeout Mitigation** (SSE heartbeat):
- Heroku H12 error fires if no bytes are sent within 55 seconds
- `HEARTBEAT_INTERVAL = 15` — backend sends `{"type": "heartbeat"}` every 15s via a background thread
- Design: SQL execution runs in `ThreadPoolExecutor`; main thread polls for results while injecting heartbeats into the event queue
- Frontend `useChat.ts` silently ignores heartbeat events (`case 'heartbeat': break`)

**Ephemeral Filesystem**:
- DuckDB file-based mode (`data.duckdb`) is lost on dyno restart — recommended setting is `DUCKDB_IN_MEMORY=true`
- Uploaded JSON files in `backend/uploads/` are also ephemeral — production use relies on S3

**QuotaGuard Static Add-on**:
- Azure SQL Server requires a whitelisted static IP — Heroku dynos have dynamic IPs
- QuotaGuard provides a SOCKS5 proxy at a static IP
- `QUOTAGUARDSTATIC_URL` env var — parsed in `database_azure.py:_get_proxy_socket()` for SOCKS5 socket creation

**Port Binding**:
- `PORT` env var injected by Heroku — used in Procfile as `$PORT`

---

## Related

**Used in projects**: [[db-chat-nl-master]]
**Features**: [[sse-streaming]]
**Technologies often used with**: [[fastapi]], [[sse]], [[duckdb]], [[pytds]]

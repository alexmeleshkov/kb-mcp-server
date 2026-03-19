# DB Chat NL — Architecture

## Overview

Natural language interface for querying fan databases using AI.

```
┌─────────────────────────────────────────────────────────────┐
│                        Frontend                              │
│                    (React + TypeScript)                      │
│              Login │ Chat │ History │ Schema View            │
└────────────────────────────┬────────────────────────────────┘
                             │ HTTPS
┌────────────────────────────▼────────────────────────────────┐
│                         Backend                              │
│                    (FastAPI + Python)                        │
│                                                              │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐   │
│  │   Database   │  │  RDS App DB  │  │   Claude API     │   │
│  │  (Adapter)   │  │ (Auth+Data)  │  │   (LLM)          │   │
│  └──────┬───────┘  └──────┬───────┘  └──────────────────┘   │
└─────────┼─────────────────┼─────────────────────────────────┘
          │                 │
    ┌─────▼─────┐    ┌──────▼──────┐
    │ Azure SQL │    │  AWS RDS    │
    │ (Ipswich) │    │ PostgreSQL  │
    │   Live    │    │ (App Data)  │
    └───────────┘    └─────────────┘
```

## Components

### 1. Frontend (React)
- **Location**: `/frontend`
- **Tech**: React 18, TypeScript, Vite
- **Features**:
  - Chat interface with streaming responses
  - User authentication (JWT-based)
  - Show/hide password toggle
  - Chat history sidebar
  - Database schema viewer
  - Query results with charts

### 2. Backend (FastAPI)
- **Location**: `/backend`
- **Tech**: Python 3.11, FastAPI, Uvicorn
- **Features**:
  - REST API endpoints
  - SSE streaming for chat responses
  - JWT authentication (bcrypt + PyJWT)
  - Azure SQL for Ipswich data queries
  - RDS PostgreSQL for app data

### 3. Data Layer

#### Database Architecture
| Database | Purpose | Location |
|----------|---------|----------|
| Azure SQL Server | Ipswich fan data (live) | `sql-sa-directsql-prod-001.database.windows.net` |
| AWS RDS PostgreSQL | App data (users, chats, learning) | `fan-data-db.cbpdozebsgdg.us-east-1.rds.amazonaws.com` |

#### Ipswich Data (Azure SQL Server - Live)
- **Server**: `sql-sa-directsql-prod-001.database.windows.net`
- **Database**: `IpswichTown_cdm`
- **Tables**: 13 (fan, communication, fan_attribute, etc.)
- **Rows**: 11M+ in communication table alone
- **Access**: Read-only, requires IP whitelist
- **Note**: Uses prefixed column names (e.g., `communication.fan_id`)

#### App Data (AWS RDS PostgreSQL)
- **Instance**: `fan-data-db.cbpdozebsgdg.us-east-1.rds.amazonaws.com`
- **Database**: `fandata`
- **Tables**:
  - `app_users` — User accounts (email, password_hash)
  - `conversations` — Chat sessions
  - `messages` — Chat messages
  - `learned_queries` — SQL learning system
- **Auth**: JWT tokens (7-day expiration)

### 4. AI Layer (Claude)
- **Model**: Claude Opus 4 (`claude-opus-4-20250514`)
- **Features**:
  - Natural language to SQL translation
  - Extended thinking for complex queries (5000 token budget)
  - Agentic tool use: `execute_sql`, `ask_clarification`
  - Query validation and retry (max 15 iterations)
  - SSE streaming with heartbeat (for Heroku 55s timeout)
  - Universal Learning System (learns from successful queries)
  - Ipswich-specific few-shot examples and glossary

## Authentication

### JWT-Based Auth (Self-Hosted)
Replaced Supabase Auth with self-hosted JWT solution:

```
User Login/Register
    │
    ▼
Backend validates credentials (bcrypt)
    │
    ▼
JWT Token generated (PyJWT, HS256)
    │
    ▼
Token stored in localStorage (7 days)
    │
    ▼
Token sent with API requests (Bearer)
    │
    ▼
Backend validates token signature
```

### Auth Endpoints
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/auth/register` | Register new user |
| POST | `/api/v1/auth/login` | Login user |
| POST | `/api/v1/auth/logout` | Logout user |
| GET | `/api/v1/auth/me` | Get current user |
| GET | `/api/v1/auth/status` | Check auth service status |

## Universal Learning System

The system learns from successful SQL queries to improve future accuracy:

```
User Question
    │
    ▼
Check learned_queries for similar questions
    │
    ▼
Include successful examples in LLM prompt
    │
    ▼
Generate SQL with few-shot learning
    │
    ▼
If successful, store query for future reference
```

**Features:**
- Stores successful queries per database
- Tracks error patterns to avoid repeating mistakes
- Auto-cleanup keeps max 100 queries per database
- Ipswich-specific static examples for common patterns

## API Endpoints

### Chat
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/chat` | Send message (async) |
| POST | `/api/v1/chat/stream` | Send message (SSE streaming) |

### Conversations (requires auth)
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/conversations` | List user's conversations |
| POST | `/api/v1/conversations` | Create new conversation |
| GET | `/api/v1/conversations/{id}` | Get conversation with messages |
| PATCH | `/api/v1/conversations/{id}` | Update conversation title |
| DELETE | `/api/v1/conversations/{id}` | Delete conversation |

### Database
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/health` | Health check |
| GET | `/api/v1/database/schema` | Get database schema |
| POST | `/api/v1/database/refresh-schema` | Refresh schema cache |

## Environment Variables

### Backend (.env / Heroku Config)
```bash
# Database mode
DB_MODE=azure

# Claude AI
ANTHROPIC_API_KEY=sk-ant-...
ANTHROPIC_MODEL=claude-opus-4-20250514

# Azure SQL Server (Ipswich Live Data)
AZURE_SQL_SERVER=sql-sa-directsql-prod-001.database.windows.net
AZURE_SQL_DATABASE=IpswichTown_cdm
AZURE_SQL_USER=ipswichtown-ro
AZURE_SQL_PASSWORD=...

# AWS RDS PostgreSQL (App Data)
POSTGRES_HOST=fan-data-db.cbpdozebsgdg.us-east-1.rds.amazonaws.com
POSTGRES_PORT=5432
POSTGRES_DATABASE=fandata
POSTGRES_USER=dbadmin
POSTGRES_PASSWORD=...

# JWT Authentication
JWT_SECRET=<random-32-byte-base64-string>

# AWS S3 (optional, for backups)
AWS_ACCESS_KEY_ID=...
AWS_SECRET_ACCESS_KEY=...
AWS_REGION=us-east-1
S3_BUCKET=fan-data-json-db
```

## Deployment

### Architecture
```
db-chat-nl/
├── frontend/          # React source
├── backend/           # FastAPI + built frontend
│   ├── static/        # Built frontend (copied from frontend/dist)
│   ├── app/           # Python application
│   ├── Procfile       # Heroku: web: uvicorn
│   └── .git/          # Separate git repo → Heroku
└── build.sh           # Build script
```

### Build & Deploy Process
```bash
# 1. Build frontend and copy to backend
./build.sh

# 2. Deploy to Heroku (from backend folder)
cd backend
git add -A
git commit -m "Deploy update"
git push heroku master

# 3. View logs
heroku logs -a db-chat-nl-app --tail
```

### Production
- **Domain**: https://www.itfcanalysis.com
- **Heroku App**: `db-chat-nl-app`
- **Heroku URL**: https://db-chat-nl-app-28437cb82343.herokuapp.com
- **Dyno**: Standard-2X (1GB RAM)
- **Add-on**: QuotaGuard Static (SOCKS5 proxy for Azure SQL)

### Heroku Commands
```bash
# Logs
heroku logs -a db-chat-nl-app --tail

# Restart
heroku restart -a db-chat-nl-app

# Config vars
heroku config -a db-chat-nl-app

# Set config var
heroku config:set KEY=value -a db-chat-nl-app
```

## File Structure

```
db-chat-nl/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── routes.py              # Main API routes
│   │   │   ├── auth_routes.py         # Auth endpoints (JWT)
│   │   │   └── conversation_routes.py # Chat history endpoints
│   │   ├── core/
│   │   │   ├── config.py              # Settings from env
│   │   │   └── logging.py             # Logger setup
│   │   ├── schemas/                   # Pydantic models
│   │   └── services/
│   │       ├── database_azure.py      # Azure SQL Server service
│   │       ├── database_pg.py         # PostgreSQL service
│   │       ├── auth.py                # JWT authentication
│   │       ├── app_data.py            # RDS app data service
│   │       ├── learning_store.py      # Query learning system
│   │       ├── ipswich_examples.py    # Static SQL examples
│   │       ├── llm.py                 # Claude integration
│   │       └── chat.py                # Chat orchestration
│   ├── scripts/
│   │   ├── rds_schema.sql             # App data schema
│   │   └── migrate_from_supabase.py   # Migration script
│   ├── static/                        # Built frontend files
│   ├── requirements.txt
│   └── Procfile
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── AuthPage.tsx           # Login (with show password)
│   │   │   ├── ChatContainer.tsx      # Main chat UI
│   │   │   └── SidebarTabs.tsx        # History + Schema tabs
│   │   ├── hooks/
│   │   │   ├── useAuth.tsx            # Auth context
│   │   │   └── useChat.ts             # Chat with streaming
│   │   └── services/
│   │       └── api.ts                 # API client
│   └── package.json
├── build.sh                           # Build frontend → backend
├── ARCHITECTURE.md                    # This file
└── README.md
```

## Migration History

### Jan 2026: Supabase → RDS PostgreSQL
**Problem**: Supabase free tier storage limit exceeded (1.42GB / 1.1GB).

**Solution**: Migrated all app data to AWS RDS PostgreSQL:
1. Created `app_users`, `conversations`, `messages`, `learned_queries` tables
2. Replaced Supabase Auth with JWT + bcrypt
3. Updated all services to use RDS connection pool

**Result**:
- No more storage limits (RDS is paid)
- Self-hosted auth (full control)
- All data in one place (RDS)

### Jan 2026: DuckDB + S3 → Azure SQL
**Problem**: DuckDB downloading Parquet files caused 40s-9min response times.

**Solution**: Connected directly to Azure SQL Server (live Ipswich data).

**Result**: Query times reduced from minutes to seconds.

## Security

- JWT tokens for authentication (HS256, 7-day expiration)
- Bcrypt password hashing (salt rounds: 12)
- Read-only queries to fan data (SELECT only)
- Query validation before execution
- CORS configured for frontend domain
- Azure SQL requires IP whitelist

## Costs

| Service | Monthly Cost |
|---------|--------------|
| Heroku (Standard-2X) | ~$50 |
| AWS RDS (db.t3.micro) | ~$15-20 |
| Azure SQL | Client pays |
| **Total** | **~$65-70** |

## Service Access

### Azure SQL (Ipswich Data)
- **Server**: `sql-sa-directsql-prod-001.database.windows.net`
- **Database**: `IpswichTown_cdm`
- **Note**: Requires IP whitelist from client

### AWS RDS (App Data)
- **Host**: `fan-data-db.cbpdozebsgdg.us-east-1.rds.amazonaws.com`
- **Console**: https://console.aws.amazon.com/rds/

### Heroku Dashboard
- **URL**: https://dashboard.heroku.com/apps/db-chat-nl-app

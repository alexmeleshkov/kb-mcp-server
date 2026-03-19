# ITFC Analysis

Natural language interface for querying Ipswich Town fan databases. Ask questions in plain English and get answers from your data.

**Live:** https://www.itfcanalysis.com

## Features

- Natural language to SQL conversion using Claude AI (Anthropic)
- Azure SQL Server for live Ipswich fan data queries
- Extended thinking for complex multi-step reasoning
- Self-hosted JWT authentication (bcrypt + PyJWT)
- Chat history persistence (AWS RDS PostgreSQL)
- Real-time SSE streaming responses
- Agentic SQL execution with clarification workflow
- Database schema viewer
- Query results with CSV export

## Tech Stack

| Component | Technology |
|-----------|------------|
| Frontend | React 18, TypeScript, Vite |
| Backend | FastAPI, Python 3.11 |
| Fan Data | Azure SQL Server (live) |
| Auth/Chats | AWS RDS PostgreSQL (self-hosted) |
| AI | Claude Opus 4 + Extended Thinking |
| Hosting | Heroku (Standard-2X) |
| Proxy | QuotaGuard Static (SOCKS5) |
| Domain | GoDaddy DNS |

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        Frontend                              │
│                    (React + TypeScript)                      │
│              Login | Chat | History | Schema View            │
└────────────────────────────┬────────────────────────────────┘
                             | HTTPS
┌────────────────────────────▼────────────────────────────────┐
│                         Backend                              │
│                    (FastAPI + Python)                        │
│                                                              │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐   │
│  │  Azure SQL   │  │   AWS RDS    │  │   Claude API     │   │
│  │  (Fan Data)  │  │ (Auth+Chats) │  │ (Opus 4 + Think) │   │
│  └──────┬───────┘  └──────┬───────┘  └──────────────────┘   │
└─────────┼─────────────────┼─────────────────────────────────┘
          |                 |
    ┌─────▼─────┐    ┌──────▼──────┐
    │Azure SQL  │    │  AWS RDS    │
    │Server     │    │ PostgreSQL  │
    │(Ipswich)  │    │ (App Data)  │
    └───────────┘    └─────────────┘
```

## Performance

| Operation | Time |
|-----------|------|
| Schema loading | ~100-200ms |
| Simple query (COUNT) | ~100-300ms |
| Complex query (JOIN) | ~500-2000ms |
| Extended thinking | ~3-5s |
| Total response | ~5-10s (LLM + thinking) |

## Quick Start

### Prerequisites

- Python 3.11+
- Node.js 20+
- Anthropic API key
- Azure SQL Server access (for Ipswich data)
- AWS RDS PostgreSQL (for app data)

### Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your credentials

# Run development server
uvicorn app.main:app --reload
```

### Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Run development server
npm run dev
```

### Build & Deploy

```bash
# Build frontend
cd frontend && npm run build

# Copy to backend static
cp -r dist/* ../backend/static/

# Deploy to Heroku (from backend folder)
cd ../backend
git add -A && git commit -m "Deploy" && git push heroku master
```

## Environment Variables

| Variable | Description |
|----------|-------------|
| `ANTHROPIC_API_KEY` | Anthropic API key |
| `ANTHROPIC_MODEL` | Claude model (default: claude-opus-4-20250514) |
| `DB_MODE` | Database mode: `azure`, `postgres`, or `duckdb` |
| `AZURE_SQL_SERVER` | Azure SQL Server host |
| `AZURE_SQL_DATABASE` | Azure SQL database name |
| `AZURE_SQL_USER` | Azure SQL username |
| `AZURE_SQL_PASSWORD` | Azure SQL password |
| `POSTGRES_HOST` | RDS PostgreSQL host (for app data) |
| `POSTGRES_PORT` | RDS PostgreSQL port (default: 5432) |
| `POSTGRES_DATABASE` | RDS database name |
| `POSTGRES_USER` | RDS username |
| `POSTGRES_PASSWORD` | RDS password |
| `JWT_SECRET` | Secret key for JWT token signing |
| `QUOTAGUARDSTATIC_URL` | QuotaGuard SOCKS5 proxy URL (Heroku add-on) |

## Database Tables (Azure SQL - Ipswich Live)

| Table | Description |
|-------|-------------|
| fan | Fan profiles (address, contact info) |
| fan_attribute | Fan attributes and preferences |
| communication | Email/SMS communications |
| ticket | Ticket purchases and allocations |
| access | Stadium entry scans (attendance) |
| fan_permission_source | Permission sources |
| fan_permission | Marketing permissions |
| fan_source | How fans discovered the club |
| merchandise_sale | Merchandise purchases |
| membership | Membership records |
| fan_gdpr | GDPR compliance data |
| hospitality | Hospitality bookings |
| ballot | Ticket ballot entries |

**Note:** Column names use prefixes (e.g., `[fan.id]`, `[ticket.fan_id_beneficiary]`)

## API Endpoints

### Authentication
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/auth/login` | Login user |
| GET | `/api/v1/auth/me` | Get current user |

### Chat
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/chat/stream` | Send message (SSE streaming) |

### Conversations
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/conversations` | List user's conversations |
| GET | `/api/v1/conversations/{id}` | Get conversation with messages |
| DELETE | `/api/v1/conversations/{id}` | Delete conversation |

### Database
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/health` | Health check |
| GET | `/api/v1/database/schema` | Get database schema |

## Usage Examples

Ask questions like:
- "How many fans are there?"
- "Show me memberships by country"
- "What are the top 10 communication sources?"
- "Count fans with email permission"

## Project Structure

```
db-chat-nl/
├── backend/
│   ├── app/
│   │   ├── api/                    # API routes
│   │   │   ├── routes.py           # Main chat/database endpoints
│   │   │   ├── auth_routes.py      # JWT authentication
│   │   │   └── conversation_routes.py
│   │   ├── core/                   # Config, logging
│   │   ├── services/               # Business logic
│   │   │   ├── database_azure.py   # Azure SQL Server service
│   │   │   ├── database_pg.py      # PostgreSQL service
│   │   │   ├── auth.py             # JWT + bcrypt auth
│   │   │   ├── app_data.py         # RDS app data service
│   │   │   ├── llm.py              # Claude + tool use
│   │   │   ├── ipswich_examples.py # Few-shot examples
│   │   │   └── learning_store.py   # Query learning system
│   │   └── main.py
│   ├── static/                     # Built frontend
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/             # React components
│   │   ├── hooks/                  # useAuth, useChat
│   │   └── services/               # API client
│   └── package.json
├── ARCHITECTURE.md                 # Detailed architecture docs
└── README.md
```

## Security

- Self-hosted JWT authentication (bcrypt + PyJWT)
- Read-only SQL queries (SELECT only)
- Query validation before execution
- Row limits on query results (max 1000)
- Azure SQL requires IP whitelist
- CORS configured for production domain

## License

MIT

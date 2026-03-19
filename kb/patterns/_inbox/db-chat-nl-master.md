# Patterns: DB Chat NL (Ipswich Town Fan Data Insights)

Source: `docs/to scan/db-chat-nl-master`
Scanned: 2026-03-18

## Agentic LLM Tool-Use Streaming Loop with SSE Heartbeat

**Category**: LLM Integration
**Location**: `backend/app/services/llm.py` — `LLMService.process_with_tools_streaming()`

**Description**: The core pattern for running a multi-turn Anthropic Claude tool-use agentic loop while simultaneously streaming partial results to the client via Server-Sent Events. The loop calls Claude with `stream=True`, emits text chunks and thinking blocks in real-time, and when Claude calls the `execute_sql` tool the SQL is dispatched to a `ThreadPoolExecutor`. While the SQL future is pending, the loop polls in 15-second intervals and emits `{"type": "heartbeat"}` events to keep the HTTP connection alive past Heroku's 55-second response timeout. On completion the successful question+SQL pair is saved to the few-shot learning store.

```python
# Thread pool for SQL execution with heartbeat
_sql_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="sql_exec")
HEARTBEAT_INTERVAL = 15  # seconds — Heroku times out at 55s

def process_with_tools_streaming(self, ...) -> Generator[dict, None, None]:
    for iteration in range(max_iterations):
        with self._client.messages.stream(**api_params) as stream:
            for event in stream:
                if event.type == "content_block_start":
                    if event.content_block.type == "thinking":
                        yield {"type": "thinking_start"}
                    # ...
                elif event.type == "content_block_delta":
                    if hasattr(event.delta, "thinking"):
                        yield {"type": "thinking", "content": event.delta.thinking}
                    elif hasattr(event.delta, "text"):
                        yield {"type": "text", "content": event.delta.text}
            response = stream.get_final_message()

        if response.stop_reason == "tool_use":
            for block in response.content:
                if block.type == "tool_use" and block.name == "execute_sql":
                    yield {"type": "tool_start", "tool": "execute_sql", "query": sql_query}

                    # Execute in thread pool, heartbeat while waiting
                    future = _sql_executor.submit(execute_sql_func, sql_query)
                    result = None
                    while result is None:
                        try:
                            result = future.result(timeout=HEARTBEAT_INTERVAL)
                        except FuturesTimeoutError:
                            yield {"type": "heartbeat"}

                    yield {"type": "tool_result", "success": True, "rows": result.row_count, ...}

            # Feed results back into the message list for next iteration
            messages.append({"role": "assistant", "content": assistant_content})
            messages.append({"role": "user", "content": tool_results})
        else:
            # Claude finished — save to learning store
            if successful_sql:
                few_shot_store.add_example(question=user_question, sql=successful_sql, ...)
            yield {"type": "done", "queries": executed_queries}
            return
```

**Reuse potential**: Any FastAPI + Anthropic application that needs to stream a multi-turn agentic tool-use loop to a browser while executing long-running backend work (DB queries, API calls). The heartbeat pattern is specifically needed when deploying to platforms with hard HTTP response timeouts (Heroku, Railway, Render).

---

## Clarification Tool in Agentic Loop

**Category**: LLM Integration
**Location**: `backend/app/services/llm.py` — `SQL_TOOLS`, `process_with_tools_streaming()`

**Description**: Alongside the `execute_sql` tool, the LLM is given an `ask_clarification` tool it can call when it detects ambiguity (e.g. multiple games matching "the Coventry game"). When Claude calls this tool, the server emits a `clarification_needed` SSE event (with question + options array), then a `waiting_for_clarification` event, then yields `done` and returns — pausing the stream. The frontend renders a button-choice UI; the user's selection is sent as a new user message, restarting the stream from the clarification point.

```python
SQL_TOOLS = [
    {
        "name": "execute_sql",
        "description": "Execute a SQL SELECT query...",
        "input_schema": {"type": "object", "properties": {"query": {...}, "reasoning": {...}}}
    },
    {
        "name": "ask_clarification",
        "description": "Ask the user to clarify when there are multiple possible interpretations...",
        "input_schema": {
            "type": "object",
            "properties": {
                "question": {"type": "string"},
                "options": {"type": "array", "items": {"type": "string"}},
                "context": {"type": "string"}
            },
            "required": ["question", "options"]
        }
    }
]

# In the streaming loop:
elif tool_name == "ask_clarification":
    yield {"type": "clarification_needed", "question": question, "options": options, "context": context}
    tool_results.append({...})
    yield {"type": "waiting_for_clarification", "question": question, "options": options}
    yield {"type": "done", "queries": executed_queries, "needs_clarification": True}
    return
```

**Reuse potential**: Any NL-to-data application where a single question can be ambiguous (multiple time periods, multiple entities). The two-tool pattern (data tool + clarification tool) cleanly separates execution from human-in-the-loop disambiguation without requiring special backend state machines.

---

## Strategy Pattern: Database Abstraction via ABC

**Category**: Architecture / Data Access
**Location**: `backend/app/services/database_base.py`, `database.py`, `database_azure.py`, `database_pg.py`, `backend/app/main.py`

**Description**: `BaseDatabaseService` is an Abstract Base Class that declares the full interface every database adapter must implement: `test_connection()`, `get_schema()`, `execute_query()`, `get_loaded_tables()`, `get_sample_data()`, `get_all_samples_for_prompt()`, and the `db_type` property. Three concrete classes implement it — `DatabaseService` (DuckDB/S3), `AzureSQLDatabaseService` (Azure SQL Server via pytds + SOCKS5 proxy), `PostgresDatabaseService` (RDS PostgreSQL). The active implementation is selected at startup from a single `DB_MODE` env var, stored in `app.state.db_service`, and consumed everywhere through the abstract interface.

```python
# database_base.py
class BaseDatabaseService(ABC):
    @abstractmethod
    def test_connection(self) -> bool: pass
    @abstractmethod
    def get_schema(self, refresh: bool = False) -> DatabaseSchema: pass
    @abstractmethod
    def execute_query(self, sql: str) -> QueryResult: pass
    @abstractmethod
    def get_all_samples_for_prompt(self, limit_per_table: int = 3) -> dict[str, list[dict]]: pass

    # Shared validation logic on the base class
    def validate_query(self, sql: str) -> tuple[bool, Optional[str]]:
        sql_upper = sql.strip().upper()
        if not (sql_upper.startswith("SELECT") or sql_upper.startswith("WITH")):
            return False, "Only SELECT queries are allowed."
        dangerous_keywords = ["INSERT", "UPDATE", "DELETE", "DROP", ...]
        for keyword in dangerous_keywords:
            if f" {keyword} " in f" {sql_upper} ":
                return False, f"Query contains forbidden keyword: {keyword}"
        return True, None

# main.py — runtime selection
if settings.db_mode == "azure":
    db_service = AzureSQLDatabaseService()
elif settings.db_mode == "postgres":
    db_service = PostgresDatabaseService()
else:
    db_service = DatabaseService()  # DuckDB default
app.state.db_service = db_service
```

**Reuse potential**: Any multi-database application that must support different backends without forking business logic. The ABC enforces the contract; the env-var switch makes it deployable to different environments without code changes.

---

## SQL Dialect Conversion (PostgreSQL → T-SQL)

**Category**: Data Access
**Location**: `backend/app/services/database_azure.py` — `AzureSQLDatabaseService._convert_sql_syntax()`

**Description**: Claude generates standard SQL (LIMIT, ILIKE, boolean literals). For Azure SQL Server (T-SQL dialect), the service converts the generated SQL on-the-fly before execution: `LIMIT N` → `SELECT TOP N`, `ILIKE` → `LIKE`, `true`/`false` → `1`/`0`. Applied only in the Azure adapter, keeping all LLM prompting dialect-agnostic.

```python
def _convert_sql_syntax(self, sql: str) -> str:
    # LIMIT → TOP (handling SELECT DISTINCT separately)
    limit_match = re.search(r'\bLIMIT\s+(\d+)\s*$', sql, re.IGNORECASE)
    if limit_match:
        limit_value = limit_match.group(1)
        sql = re.sub(r'\bLIMIT\s+\d+\s*$', '', sql, flags=re.IGNORECASE)
        if re.match(r'^SELECT\s+DISTINCT\s+', sql, re.IGNORECASE):
            sql = re.sub(r'^SELECT\s+DISTINCT\s+', f'SELECT DISTINCT TOP {limit_value} ', sql, flags=re.IGNORECASE)
        else:
            sql = re.sub(r'^SELECT\s+', f'SELECT TOP {limit_value} ', sql, flags=re.IGNORECASE)

    sql = re.sub(r'\bILIKE\b', 'LIKE', sql, flags=re.IGNORECASE)
    sql = re.sub(r'\btrue\b', '1', sql, flags=re.IGNORECASE)
    sql = re.sub(r'\bfalse\b', '0', sql, flags=re.IGNORECASE)
    return sql
```

**Reuse potential**: Any NL-to-SQL application targeting multiple DB dialects. Centralising dialect normalization in the adapter layer means the LLM prompt and all other code stay database-agnostic.

---

## SOCKS5 Proxy Socket for TCP Database Connection

**Category**: Data Access
**Location**: `backend/app/services/database_azure.py` — `AzureSQLDatabaseService._get_proxy_socket()`

**Description**: Azure SQL Server traffic must route through a static-IP SOCKS5 proxy (QuotaGuard) for firewall whitelisting on Heroku. A raw `socks.socksocket` is created, connected to the SOCKS5 endpoint, and passed into `pytds.connect(sock=proxy_sock)`. The proxy is optional — if `QUOTAGUARDSTATIC_URL` is absent the code falls back to direct connection. HTTP-based connections (Supabase, S3) are not affected because the proxy socket is only applied per-connection.

```python
def _get_proxy_socket(self, server: str, port: int):
    import socks, socket
    proxy_url = os.environ.get('QUOTAGUARDSTATIC_URL')
    if not proxy_url:
        return None  # Direct connection fallback

    parsed = urlparse(proxy_url)
    sock = socks.socksocket(socket.AF_INET, socket.SOCK_STREAM)
    sock.set_proxy(
        proxy_type=socks.SOCKS5,
        addr=parsed.hostname,
        port=1080,          # SOCKS5 port (HTTP proxy is on 9293)
        username=parsed.username,
        password=parsed.password
    )
    sock.settimeout(30)
    sock.connect((server, port))
    return sock

# Usage:
proxy_sock = self._get_proxy_socket(server, port)
connect_kwargs = {'server': server, 'user': ..., 'database': ..., ...}
if proxy_sock:
    connect_kwargs['sock'] = proxy_sock
self._conn = pytds.connect(**connect_kwargs)
```

**Reuse potential**: Any Heroku-deployed application that needs to connect to a network-restricted SQL Server (or other TCP service) via a SOCKS5 proxy. The pattern is also applicable to any pytds/pyodbc scenario requiring per-connection proxy isolation.

---

## LRU Query Cache Keyed by MD5(question + schema_hash)

**Category**: State Management
**Location**: `backend/app/services/query_intelligence.py` — `QueryCache`

**Description**: An `OrderedDict`-based LRU cache stores query results keyed by `MD5(normalized_question + ":" + schema_hash)`. On each lookup the entry is moved to the end (most-recently used); on insert if the cache exceeds `max_size`, the first (oldest) item is evicted. The cache is a module-level singleton accessed via `get_query_cache()`.

```python
class QueryCache:
    def __init__(self, max_size: int = 100):
        self._cache: OrderedDict[str, dict] = OrderedDict()
        self._max_size = max_size

    def _make_key(self, question: str, schema_hash: str) -> str:
        normalized = question.lower().strip()
        return hashlib.md5(f"{normalized}:{schema_hash}".encode()).hexdigest()

    def get(self, question: str, schema_hash: str) -> dict | None:
        key = self._make_key(question, schema_hash)
        if key in self._cache:
            self._cache.move_to_end(key)  # LRU update
            return self._cache[key]
        return None

    def set(self, question: str, schema_hash: str, result: dict) -> None:
        key = self._make_key(question, schema_hash)
        self._cache[key] = {**result, "cached_at": datetime.now().isoformat()}
        self._cache.move_to_end(key)
        while len(self._cache) > self._max_size:
            self._cache.popitem(last=False)  # Evict oldest

_query_cache: QueryCache | None = None
def get_query_cache() -> QueryCache:
    global _query_cache
    if _query_cache is None:
        _query_cache = QueryCache()
    return _query_cache
```

**Reuse potential**: Lightweight in-process LRU cache for any expensive computation keyed by a string. Particularly useful for NL-to-SQL where repeated identical questions should not re-invoke the LLM.

---

## Persisted Few-Shot Learning Store with Usage-Count Boosting

**Category**: LLM Integration / State Management
**Location**: `backend/app/services/learning_store.py` — `LearningStore`; `backend/app/services/query_intelligence.py` — `FewShotStore`

**Description**: Every successful NL→SQL pair is persisted to RDS PostgreSQL via `AppDataService.save_learned_query()`. On the next query, `LearningStore.get_similar_examples()` scores stored questions by weighted keyword overlap with the new question, then boosts scores by `usage_count` (how many times that example was used successfully). The top 3 are prepended to the LLM prompt as few-shot examples. When the same question is asked again, `usage_count` is incremented. An in-memory cache layer avoids hitting the DB on every request.

```python
class LearningStore:
    def get_similar_examples(self, question: str, max_examples: int = 3) -> list[dict]:
        question_words = set(question.lower().split())
        key_terms = {'count': 2, 'how many': 3, 'percentage': 3, 'average': 3, 'top': 2, ...}

        scored = []
        for example in self._memory_cache:
            ex_words = set(example.get('question', '').lower().split())
            overlap_words = question_words & ex_words
            score = sum(key_terms.get(w, 1) for w in overlap_words)
            # Boost by usage frequency
            score *= (1 + min(example.get('usage_count', 1), 10) * 0.1)
            if score > 0:
                scored.append((score, example))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [{'question': ex['question'], 'sql': ex['sql']} for _, ex in scored[:max_examples]]

    def add_successful_query(self, question: str, sql_query: str, ...):
        existing = self._find_similar_query(question)
        if existing:
            self._increment_usage(existing)  # Boost existing instead of duplicating
            return
        # Persist to RDS + in-memory cache
        self._memory_cache.append(record)
        self._app_data.save_learned_query(database_id=self.database_id, ...)
```

**Reuse potential**: Any NL-to-SQL (or NL-to-query) application that wants to self-improve from successful interactions. The pattern decouples the learning mechanism from the LLM call — the store can be swapped for a vector DB or semantic search without touching the prompt pipeline.

---

## FastAPI Lifespan Service Initialization with app.state

**Category**: Architecture
**Location**: `backend/app/main.py` — `lifespan()` async context manager

**Description**: All services are initialized once inside an `@asynccontextmanager` lifespan function and stored on `app.state`. Route handlers access services via `request.app.state.db_service` etc. — no global variables and no dependency-injection framework required. Two independent connection pools are managed: an RDS pool for app data (auth, conversations) and the business DB service selected by `DB_MODE`. Graceful shutdown closes the RDS pool in the lifespan's `yield` finally block.

```python
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize RDS connection pool (optional)
    if PSYCOPG2_AVAILABLE and settings.postgres_host:
        app_db_pool = pool.ThreadedConnectionPool(minconn=1, maxconn=5, ...)
        init_app_data_service(app_db_pool)
        init_auth_service(app_db_pool)

    # Initialize business DB service (strategy pattern)
    db_service = AzureSQLDatabaseService() if settings.db_mode == "azure" else DatabaseService()

    # Initialize LLM + chat services with DI
    llm_service = LLMService()
    chat_service = ChatService(db_service, llm_service)

    # Store in app.state for route access
    app.state.db_service = db_service
    app.state.llm_service = llm_service
    app.state.chat_service = chat_service

    yield  # Application runs here

    # Graceful shutdown
    if app_db_pool:
        app_db_pool.closeall()

app = FastAPI(..., lifespan=lifespan)
# Route handler access:
# db_service = request.app.state.db_service
```

**Reuse potential**: Standard pattern for any FastAPI application with stateful services (DB pools, ML models, API clients). The lifespan approach replaces deprecated `startup`/`shutdown` event handlers and integrates naturally with pytest's `TestClient`.

---

## Pydantic Settings with lru_cache Singleton

**Category**: Configuration
**Location**: `backend/app/core/config.py`

**Description**: `BaseSettings` (pydantic-settings) reads all configuration from environment variables and `.env` file. The `get_settings()` function is decorated with `@lru_cache`, making it a process-level singleton — the first call creates and caches the `Settings` instance; all subsequent calls return the same object with zero overhead. This avoids re-parsing env vars on every request.

```python
class Settings(BaseSettings):
    app_name: str = "DB Chat NL"
    anthropic_api_key: str = Field(..., description="Anthropic API key")
    anthropic_model: str = Field(default="claude-opus-4-20250514")
    db_mode: str = Field(default="duckdb")  # "duckdb" | "postgres" | "azure"
    enable_extended_thinking: bool = Field(default=True)
    thinking_budget_tokens: int = Field(default=5000)
    jwt_secret: str = Field(default="change-this-in-production")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False

@lru_cache
def get_settings() -> Settings:
    return Settings()
```

**Reuse potential**: Universal FastAPI/Python configuration pattern. The `@lru_cache` singleton avoids the common mistake of instantiating `BaseSettings` on every call (which re-reads the environment each time). For tests, call `get_settings.cache_clear()` to reset between test cases.

---

## In-Memory LRU Conversation Store with OrderedDict

**Category**: State Management
**Location**: `backend/app/services/conversations.py` — `ConversationStore`

**Description**: Active chat sessions are stored in an `OrderedDict` acting as an LRU cache. On each `get_conversation()` call, the entry is moved to the end via `move_to_end()`. When a new conversation is created and the store exceeds `MAX_CONVERSATIONS=100`, `popitem(last=False)` evicts the least-recently-used entry. Each `Conversation` object caps its message list at `MAX_MESSAGES_PER_CONVERSATION=50` by trimming the oldest messages on every `add_message()`.

```python
class ConversationStore:
    def __init__(self):
        self._conversations: OrderedDict[UUID, Conversation] = OrderedDict()

    def get_conversation(self, conversation_id: UUID) -> Conversation | None:
        conv = self._conversations.get(conversation_id)
        if conv:
            self._conversations.move_to_end(conversation_id)  # Mark as recently used
        return conv

    def _evict_if_needed(self) -> None:
        while len(self._conversations) > MAX_CONVERSATIONS:
            oldest_id, _ = self._conversations.popitem(last=False)

class Conversation:
    def add_message(self, role: str, content: str, ...) -> None:
        self.messages.append(ConversationMessage(role=role, content=content))
        if len(self.messages) > MAX_MESSAGES_PER_CONVERSATION:
            self.messages = self.messages[-MAX_MESSAGES_PER_CONVERSATION:]

conversation_store = ConversationStore()  # Module-level singleton
```

**Reuse potential**: Any single-process chat or session application that needs bounded in-memory context windows. Note the single-worker caveat: this does not scale across multiple Gunicorn workers or pods — a Redis-backed store is needed for horizontal scaling.

---

## Singleton Service Registry with init/get Functions

**Category**: Architecture
**Location**: `backend/app/services/auth.py`, `backend/app/services/app_data.py`

**Description**: Each service module declares a module-level `_service: Optional[ServiceClass] = None` variable and two functions: `init_*_service(db_pool)` (called once at startup with the real pool) and `get_*_service()` (called by route handlers). This provides a lazy singleton pattern without a DI framework. FastAPI's `Depends()` wraps `get_*_service()` to make services available in route functions.

```python
# auth.py
_auth_service: Optional[AuthService] = None

def init_auth_service(db_pool) -> AuthService:
    global _auth_service
    _auth_service = AuthService(db_pool)
    return _auth_service

def get_auth_service(db_pool=None) -> Optional[AuthService]:
    global _auth_service
    if _auth_service is None and db_pool is not None:
        _auth_service = AuthService(db_pool)
    return _auth_service

# In auth_routes.py:
def get_auth() -> Optional[AuthService]:
    return get_auth_service()

async def register(
    request: RegisterRequest,
    auth: Optional[AuthService] = Depends(get_auth)
):
    if not auth:
        raise HTTPException(status_code=503, detail="Authentication service unavailable")
    ...
```

**Reuse potential**: FastAPI projects needing stateful services (DB pools, external API clients) without reaching for a full DI framework like `dependency-injector`. The `Optional` return type allows graceful degradation when optional services (like auth) are not configured.

---

## Self-Hosted JWT Authentication Service with bcrypt

**Category**: Architecture / Error Handling
**Location**: `backend/app/services/auth.py`, `backend/app/api/auth_routes.py`

**Description**: Complete self-contained authentication replacing an external auth service (Supabase Auth). `AuthService` wraps a psycopg2 connection pool. `hash_password()` uses bcrypt with `gensalt()`. `create_token()` embeds `user_id`, `email`, `is_admin`, `exp` (7 days), `iat` in a PyJWT HS256 token. `verify_token()` decodes and returns the payload, catching `ExpiredSignatureError` and `InvalidTokenError` separately. All register/login methods return `{'error': str}` on failure rather than raising — the caller (route handler) converts to `HTTPException`.

```python
JWT_ALGORITHM = 'HS256'
JWT_EXPIRATION_HOURS = 24 * 7  # 1 week

class AuthService:
    def hash_password(self, password: str) -> str:
        return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

    def verify_password(self, password: str, password_hash: str) -> bool:
        try:
            return bcrypt.checkpw(password.encode('utf-8'), password_hash.encode('utf-8'))
        except Exception:
            return False

    def create_token(self, user_id: str, email: str, is_admin: bool = False) -> str:
        payload = {
            'user_id': user_id, 'email': email, 'is_admin': is_admin,
            'exp': datetime.utcnow() + timedelta(hours=JWT_EXPIRATION_HOURS),
            'iat': datetime.utcnow()
        }
        return jwt.encode(payload, _get_jwt_secret(), algorithm=JWT_ALGORITHM)

    def verify_token(self, token: str) -> Optional[dict]:
        try:
            payload = jwt.decode(token, _get_jwt_secret(), algorithms=[JWT_ALGORITHM])
            return {'user_id': payload['user_id'], 'email': payload['email'], 'is_admin': payload.get('is_admin', False)}
        except jwt.ExpiredSignatureError:
            return None
        except jwt.InvalidTokenError:
            return None

    def login(self, email: str, password: str) -> dict:
        # Returns {'user': ..., 'token': ...} on success, {'error': ...} on failure
        conn = self._get_connection()
        try:
            ...
        except Exception as e:
            return {'error': str(e)}
        finally:
            self._put_connection(conn)
```

**Reuse potential**: FastAPI projects needing JWT auth without Supabase, Auth0, or other external services. The error-dict return pattern (instead of exceptions) makes it easy to forward structured errors to clients.

---

## Role-Based Admin Dependency

**Category**: Architecture / Error Handling
**Location**: `backend/app/api/admin_routes.py` — `require_admin()`

**Description**: A FastAPI `Depends`-injectable async function that extracts the Bearer token, verifies it, and checks `is_admin` in the JWT payload. Returns 401 if token is missing or invalid, 403 if user is not admin, 503 if auth service is unavailable. All admin routes declare `admin_user: dict = Depends(require_admin)` — no further auth logic needed in handlers.

```python
async def require_admin(
    authorization: str = Header(None),
    auth: Optional[AuthService] = Depends(get_auth)
) -> dict:
    if not auth:
        raise HTTPException(status_code=503, detail="Auth service unavailable")
    if not authorization or not authorization.startswith('Bearer '):
        raise HTTPException(status_code=401, detail="Missing authorization token")
    token = authorization.replace('Bearer ', '')
    user = auth.verify_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    if not user.get('is_admin'):
        raise HTTPException(status_code=403, detail="Admin access required")
    return user

@router.get("/conversations")
async def get_all_conversations(
    admin_user: dict = Depends(require_admin),
    app_data: Optional[AppDataService] = Depends(get_app_data)
):
    ...
```

**Reuse potential**: Any FastAPI application with multi-tier access control (regular users + admins). Composing dependencies — `require_admin` itself depends on `get_auth` — keeps each concern isolated.

---

## Dual Storage: In-Memory Conversation + Persistent PostgreSQL

**Category**: Architecture / Data Access
**Location**: `backend/app/api/routes.py` — `stream_chat()`

**Description**: Chat uses two parallel storage mechanisms with different purposes. An in-memory `ConversationStore` (bounded LRU) stores the conversation context fed to the LLM on each request — fast, no serialization overhead. A PostgreSQL `AppDataService` persists conversations and messages for the authenticated user's conversation list and admin view. Both are written on each message — the PostgreSQL write is best-effort (if unavailable, the in-memory path still works). The `conversation_id` returned to the client is the PostgreSQL UUID when available, falling back to the in-memory UUID.

```python
async def stream_chat(request: Request, chat_request: ChatRequest, ...):
    # Authenticate and resolve PostgreSQL conversation_id
    pg_conversation_id = None
    if user_id and app_data:
        new_conv = app_data.create_conversation(user_id, title)
        pg_conversation_id = new_conv['id']
        app_data.add_message(pg_conversation_id, "user", chat_request.message)

    # In-memory conversation for LLM context
    conversation = conversation_store.get_or_create(chat_request.conversation_id)
    history = conversation.get_history_for_llm(max_messages=10)
    conversation.add_message(role="user", content=chat_request.message)

    def generate_events():
        for event in llm_service.process_with_tools_streaming(...):
            if event.get("type") == "done":
                # Merge conversation IDs
                final_conv_id = pg_conversation_id or str(conversation.id)
                event["conversation_id"] = final_conv_id
                # Persist assistant reply to PostgreSQL
                if pg_conversation_id and app_data:
                    app_data.add_message(pg_conversation_id, "assistant", full_response)
            yield f"data: {json.dumps(event)}\n\n"

    return StreamingResponse(generate_events(), media_type="text/event-stream",
                             headers={"X-Accel-Buffering": "no"})
```

**Reuse potential**: Any chat application needing both real-time LLM context windows and durable user-facing history. The pattern gracefully degrades when the DB is unavailable.

---

## SSE StreamingResponse with nginx Buffering Disabled

**Category**: Data Flow
**Location**: `backend/app/api/routes.py` — `stream_chat()`

**Description**: FastAPI `StreamingResponse` with `media_type="text/event-stream"` is used to push SSE events. Three headers are required for production SSE: `Cache-Control: no-cache` prevents proxies from buffering, `Connection: keep-alive` keeps the TCP socket open, `X-Accel-Buffering: no` disables nginx proxy buffering (critical for Heroku and any nginx reverse proxy setup — without this nginx buffers the entire response before forwarding).

```python
return StreamingResponse(
    generate_events(),
    media_type="text/event-stream",
    headers={
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
        "X-Accel-Buffering": "no"  # Disables nginx buffering — critical for SSE
    }
)

# Each event is formatted as:
yield f"data: {json.dumps(event)}\n\n"
```

**Reuse potential**: Any FastAPI SSE endpoint deployed behind nginx (Heroku, Railway, any Docker deployment). The `X-Accel-Buffering: no` header is easy to miss and causes confusing issues where events only appear in bulk after the stream completes.

---

## psycopg2 Connection Pool CRUD Service

**Category**: Data Access
**Location**: `backend/app/services/app_data.py` — `AppDataService`

**Description**: `AppDataService` wraps a psycopg2 `ThreadedConnectionPool`. Two helper methods `_get_connection()` / `_put_connection()` handle both pool and direct-connection modes (duck-typed on `hasattr(db, 'getconn')`). Every public method follows the same pattern: acquire connection, open cursor, execute parameterized query, commit or rollback, close cursor, return connection to pool — all in a `try/except/finally`. RETURNING clauses are used on INSERT statements to avoid separate SELECT round-trips.

```python
class AppDataService:
    def _get_connection(self):
        if hasattr(self._db, 'getconn'):
            return self._db.getconn()
        return self._db

    def _put_connection(self, conn):
        if hasattr(self._db, 'putconn'):
            self._db.putconn(conn)

    def create_conversation(self, user_id: str, title: str) -> Optional[dict]:
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                """INSERT INTO conversations (user_id, title)
                   VALUES (%s, %s)
                   RETURNING id, user_id, title, created_at, updated_at""",
                (user_id, title)
            )
            row = cur.fetchone()
            conn.commit()
            return {'id': str(row[0]), 'title': row[2], ...} if row else None
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to create conversation: {e}")
            return None
        finally:
            cur.close()
            self._put_connection(conn)
```

**Reuse potential**: FastAPI projects using raw psycopg2 without SQLAlchemy. The pool-or-connection duck-typing makes the service testable with a single connection (no pool needed in tests).

---

## Typed SSE Client with ReadableStream + TextDecoder

**Category**: Data Flow
**Location**: `frontend/src/services/api.ts` — `sendMessageStreaming()`

**Description**: The browser `EventSource` API only supports GET requests and cannot send custom headers (needed for JWT Bearer auth). This implementation uses `fetch()` with `ReadableStream` to POST the request with auth headers, then reads the stream chunk-by-chunk via `reader.read()`, decodes with `TextDecoder(stream: true)`, splits on `\n`, and parses `data: <json>` lines. Incomplete lines are buffered across chunks. All 9 SSE event types are modeled as a TypeScript discriminated union (`StreamEvent`).

```typescript
export type StreamEvent =
  | StreamThinkingStartEvent   // {type: 'thinking_start'}
  | StreamThinkingEvent        // {type: 'thinking', content: string}
  | StreamThinkingEndEvent     // {type: 'thinking_end'}
  | StreamTextEvent            // {type: 'text', content: string}
  | StreamToolStartEvent       // {type: 'tool_start', tool: string, query: string}
  | StreamToolResultEvent      // {type: 'tool_result', query: string, success: boolean, rows?: number, ...}
  | StreamErrorEvent           // {type: 'error', message: string}
  | StreamDoneEvent            // {type: 'done', queries: [...], conversation_id?: string}
  | StreamHeartbeatEvent       // {type: 'heartbeat'}
  | StreamClarificationEvent   // {type: 'clarification_needed', question: string, options: string[]}
  | StreamWaitingForClarificationEvent;

export async function sendMessageStreaming(
  message: string,
  onEvent: (event: StreamEvent) => void,
  signal?: AbortSignal,
  conversationId?: string | null
): Promise<void> {
  const response = await fetch(`${API_BASE}/chat/stream`, {
    method: 'POST',
    headers: {'Content-Type': 'application/json', ...getAuthHeaders()},
    body: JSON.stringify({message, conversation_id: conversationId || undefined}),
    signal,
  });

  const reader = response.body?.getReader();
  const decoder = new TextDecoder();
  let buffer = '';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split('\n');
    buffer = lines.pop() || '';  // Keep incomplete line in buffer

    for (const line of lines) {
      if (line.startsWith('data: ')) {
        const event = JSON.parse(line.slice(6)) as StreamEvent;
        onEvent(event);
      }
    }
  }
}
```

**Reuse potential**: Any React/TypeScript application consuming SSE from a POST endpoint with auth headers. Avoids the `EventSource` API limitations entirely. The discriminated union enables exhaustive type-checking of all event types in consumers.

---

## SSE Streaming State Machine React Hook

**Category**: State Management
**Location**: `frontend/src/hooks/useChat.ts` — `useChat()`

**Description**: A custom React hook manages the full lifecycle of a streaming chat interaction. `StreamingState` tracks 9 sub-states: `isStreaming`, `currentText`, `currentQuery`, `queryStatus`, `isThinking`, `thinkingText`, `elapsedMs`, `progressStage` (5-value enum), and `clarification`. A `useRef<AbortController>` enables cancellation at any point. A `useRef<number>` start timestamp drives a `setInterval` elapsed-time ticker (started/stopped by a `useEffect` watching `isStreaming`). Each SSE event type transitions specific state fields without overwriting others via `setState(prev => ({...prev, newField: value}))`.

```typescript
type ProgressStage = 'connecting' | 'thinking' | 'generating_sql' | 'executing_query' | 'processing_results';

interface StreamingState {
  isStreaming: boolean;
  currentText: string;
  currentQuery: string | null;
  queryStatus: 'idle' | 'executing' | 'success' | 'error';
  isThinking: boolean;
  thinkingText: string;
  elapsedMs: number;
  progressStage: ProgressStage;
  clarification: ClarificationRequest | null;
}

export function useChat(): UseChatResult {
  const abortControllerRef = useRef<AbortController | null>(null);
  const startTimeRef = useRef<number | null>(null);
  const timerRef = useRef<number | null>(null);

  // Elapsed timer driven by isStreaming flag
  useEffect(() => {
    if (streamingState.isStreaming && startTimeRef.current) {
      timerRef.current = window.setInterval(() => {
        setStreamingState(prev => ({...prev, elapsedMs: Date.now() - startTimeRef.current!}));
      }, 100);
    } else {
      if (timerRef.current) clearInterval(timerRef.current);
    }
  }, [streamingState.isStreaming]);

  // Event-driven state transitions
  switch (event.type) {
    case 'thinking_start': setStreamingState(prev => ({...prev, isThinking: true, progressStage: 'thinking'})); break;
    case 'tool_start':     setStreamingState(prev => ({...prev, currentQuery: event.query, queryStatus: 'executing', progressStage: 'executing_query'})); break;
    case 'clarification_needed': setStreamingState(prev => ({...prev, clarification: {question: event.question, options: event.options}})); break;
    case 'done':           /* Build final message, reset all state */ break;
  }
}
```

**Reuse potential**: React applications with multi-stage streaming operations (LLM calls, file processing, etc.) where the UI must reflect distinct progress stages. The ref-based AbortController and elapsed-timer approach avoids stale closures.

---

## React Context Auth Provider with localStorage JWT

**Category**: State Management
**Location**: `frontend/src/hooks/useAuth.tsx` — `AuthProvider`, `useAuth()`

**Description**: `AuthContext` is created with `createContext<AuthContextType | null>(null)`. `AuthProvider` wraps the application; on mount a `useEffect` reads `localStorage.getItem('auth_token')`, calls `getCurrentUser()` to validate it (removing the token on failure), and sets `isLoading` state during the check. Login/register/logout are `useCallback` memoized. `useAuth()` throws if called outside `AuthProvider` — a deliberate guard.

```typescript
export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  // Session restoration on mount
  useEffect(() => {
    const token = getAuthToken();
    if (token) {
      getCurrentUser()
        .then(setUser)
        .catch(() => { removeAuthToken(); setUser(null); })
        .finally(() => setIsLoading(false));
    } else {
      setIsLoading(false);
    }
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const response = await apiLogin(email, password);
    setAuthToken(response.access_token);  // localStorage
    setUser(response.user);
  }, []);

  return (
    <AuthContext.Provider value={{user, isLoading, isAuthenticated: !!user, isAdmin: !!user?.is_admin, login, register, logout}}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextType {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth must be used within an AuthProvider');
  return context;
}
```

**Reuse potential**: Standard React auth context pattern for any JWT-based SPA. The session-restoration `useEffect` is the key detail — it prevents a flash of unauthenticated UI on page reload.

---

## Auto-Detecting Chart Type from SQL Result Column Types

**Category**: Data Flow / Architecture
**Location**: `frontend/src/components/QueryChart.tsx` — `analyzeData()`

**Description**: SQL query results are analyzed to determine charting viability and axis mapping without any user configuration. The first column that contains string values becomes the label axis; all columns containing numeric values become datasets. If no numeric columns exist, no chart is rendered (`returns null`). The user can then switch between Bar, Line, and Pie (Pie only available for single-dataset results).

```typescript
function analyzeData(columns: string[], data: unknown[][]) {
  // Find label column: first column with any string value
  const labelColIndex = columns.findIndex((_, idx) =>
    data.some(row => typeof row[idx] === 'string' && row[idx] !== null)
  );

  // Find all numeric columns (excluding the label column)
  const numericColIndices: number[] = [];
  columns.forEach((_, idx) => {
    const hasNumeric = data.some(row => {
      const val = row[idx];
      return typeof val === 'number' ||
        (typeof val === 'string' && !isNaN(parseFloat(val)) && val.trim() !== '');
    });
    if (hasNumeric && idx !== labelColIndex) {
      numericColIndices.push(idx);
    }
  });

  if (numericColIndices.length === 0) return null;  // Not chartable

  return {labelColIndex, numericColIndices, labelColumn: columns[labelColIndex], numericColumns: numericColIndices.map(i => columns[i])};
}
```

**Reuse potential**: Any data exploration UI where SQL or API results should be optionally visualizable. The zero-configuration approach (no chart type declaration from backend) works well for ad-hoc query UIs.

---

## Thread-Safe Singleton Task Manager

**Category**: Architecture / State Management
**Location**: `backend/app/services/tasks.py` — `TaskManager`

**Description**: `TaskManager` uses the double-checked locking singleton pattern with a class-level `threading.Lock()` to guarantee a single instance across all requests. `run_task()` spawns a daemon thread per task, updating `task.status`, `task.progress`, and `task.result` as the function executes. Tasks are stored in a dict by UUID; `cleanup_old_tasks()` removes entries older than 24 hours.

```python
class TaskManager:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:  # Double-checked locking
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._tasks: dict[UUID, Task] = {}
        return cls._instance

    def run_task(self, task_id: UUID, func: Callable, *args, **kwargs) -> None:
        task = self._tasks[task_id]
        def _run():
            try:
                task.status = TaskStatus.RUNNING
                task.progress = 10
                result = func(*args, **kwargs)
                task.result = result
                task.status = TaskStatus.COMPLETED
                task.progress = 100
            except Exception as e:
                task.status = TaskStatus.FAILED
                task.error = str(e)

        thread = threading.Thread(target=_run, daemon=True)
        thread.start()

task_manager = TaskManager()  # Module-level singleton access
```

**Reuse potential**: FastAPI applications needing async background task execution and status polling without Celery. The singleton pattern ensures tasks created in one request are retrievable from another.

---

## Database Schema Dataclasses with LLM-Formatted String Methods

**Category**: Data Access / LLM Integration
**Location**: `backend/app/models/database.py` — `ColumnInfo`, `TableInfo`, `DatabaseSchema`

**Description**: Database schema metadata is modeled as `@dataclass` classes with methods for converting to LLM-friendly string representations. `TableInfo.to_schema_string()` produces a `CREATE TABLE`-like DDL string; `to_compact_string()` produces a single-line `tablename: col (type), col (type)` format. `DatabaseSchema.to_schema_string()` concatenates all tables with row-count comments. These methods are called directly when building LLM system prompts, making the schema formatting co-located with the schema model.

```python
@dataclass
class TableInfo:
    name: str
    schema_name: str = "main"
    columns: list[ColumnInfo] = field(default_factory=list)
    row_count: Optional[int] = None

    def to_schema_string(self) -> str:
        columns_str = ",\n    ".join(col.to_schema_string() for col in self.columns)
        return f"CREATE TABLE {self.name} (\n    {columns_str}\n)"

    def to_compact_string(self) -> str:
        columns = ", ".join(f"{c.name} ({c.data_type})" for c in self.columns)
        return f"{self.name}: {columns}"

@dataclass
class DatabaseSchema:
    tables: list[TableInfo] = field(default_factory=list)

    def to_schema_string(self) -> str:  # Full DDL for detailed prompts
        ...
    def to_compact_string(self) -> str:  # One-liner per table for short prompts
        return "\n".join(table.to_compact_string() for table in self.tables)
    def get_table(self, name: str) -> Optional[TableInfo]:
        return next((t for t in self.tables if t.name.lower() == name.lower()), None)
```

**Reuse potential**: Any NL-to-SQL application using Anthropic or other LLMs. Keeping schema-to-string formatting on the model class (rather than in the prompt-building code) keeps prompt construction clean and makes it easy to switch between compact/verbose formats based on token budget.

---

## Static Few-Shot Example Files with Domain Glossary

**Category**: LLM Integration
**Location**: `backend/app/services/ipswich_examples.py`

**Description**: Domain-specific few-shot examples and terminology are stored as plain Python data structures (list of dicts, string constant) in a dedicated file. Examples include not just `question`/`sql` pairs but also `workflow` descriptions (multi-step plans), `discovery_sql` for ambiguity detection, and `category` labels. The `IPSWICH_GLOSSARY` string documents two fields that look similar but mean different things (`[fan.address_country]` vs `[fan_gdpr.country]`) — a critical LLM context hint. Examples are loaded only when the database ID matches the Ipswich database.

```python
IPSWICH_GLOSSARY = """
## Domain Terms
- **GA tickets** = General Admission tickets
- **[fan.address_country]** = ACTUAL COUNTRY NAMES (use for "by country" questions!)
- **[fan_gdpr.country]** = REGION CATEGORIES only (EU vs Non-EU)
"""

IPSWICH_FEW_SHOT_EXAMPLES = [
    {
        "question": "How many fans went to the Coventry game?",
        "workflow": "STEP 1: Run discovery query. STEP 2: If 2+ games → call ask_clarification. STEP 3: Run final query.",
        "discovery_sql": "SELECT DISTINCT [access.product_opponent_name], CAST([access.product_start_datetime] AS DATE)...",
        "action_if_multiple": "CALL ask_clarification...",
        "final_sql_after_clarification": "SELECT COUNT(DISTINCT [access.fan_id])...",
        "category": "clarification_required"
    },
    ...
]

def get_ipswich_examples() -> list[dict]:
    return IPSWICH_FEW_SHOT_EXAMPLES

def get_ipswich_glossary() -> str:
    return IPSWICH_GLOSSARY
```

**Reuse potential**: Any domain-specific NL-to-SQL application. Separating static examples from code allows non-developers to curate examples. The workflow/multi-step pattern in examples (not just Q+SQL pairs) teaches the LLM complex reasoning flows.

---

## DuckDB S3 View Registration with Column Name Normalization

**Category**: Data Access
**Location**: `backend/app/services/database.py` — `DatabaseService._register_s3_files()`

**Description**: On startup, S3 bucket contents are listed via boto3. For each file (preferring Parquet over JSON), a DuckDB `CREATE OR REPLACE VIEW` is built that aliases raw column names — stripping nested-object dot-prefixes like `"communication.source"` → `"source"`. This means queries can use clean column names even when the underlying Parquet/JSON has prefixed columns. Views reference S3 directly so data stays on S3 and is read on-demand.

```python
def _register_s3_files(self) -> None:
    parquet_files = [obj['Key'] for obj in contents if obj['Key'].endswith('.parquet')]
    json_files = [obj['Key'] for obj in contents if obj['Key'].endswith('.json')]
    files_to_load = parquet_files if parquet_files else json_files  # Prefer Parquet

    for filename in files_to_load:
        table_name = self._sanitize_table_name(Path(filename).stem)
        s3_path = f"s3://{settings.s3_bucket}/{filename}"

        # Sample to get raw column names
        sample_result = self._conn.execute(f"SELECT * FROM read_parquet('{s3_path}') LIMIT 1")
        raw_columns = [desc[0] for desc in sample_result.description]

        # Build aliases to strip dot-prefixes
        col_aliases = [
            f'"{col}" AS "{col.split(".")[-1]}"' if '.' in col else f'"{col}"'
            for col in raw_columns
        ]
        self._conn.execute(f"""
            CREATE OR REPLACE VIEW {table_name} AS
            SELECT {', '.join(col_aliases)}
            FROM read_parquet('{s3_path}')
        """)
```

**Reuse potential**: Any application using DuckDB with S3-hosted Parquet/JSON data. The view-based approach keeps data in S3 (no local copy) while presenting clean column names. The Parquet-over-JSON preference is important for query performance.

---

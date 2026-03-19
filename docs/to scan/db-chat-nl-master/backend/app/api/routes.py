"""
API routes for the chat application.
"""

import json
import shutil
from pathlib import Path
from uuid import UUID, uuid4
from typing import Optional

import boto3
from botocore.exceptions import ClientError
from fastapi import APIRouter, File, HTTPException, Request, UploadFile, status, Header
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from ..schemas.chat import ChatRequest, ChatResponse, ConversationHistory, TaskStatusResponse
from ..services.database import UPLOAD_DIR
from ..services.tasks import task_manager, TaskStatus
from ..services.conversations import conversation_store
from ..services.auth import get_auth_service
from ..services.app_data import get_app_data_service
from ..core.config import get_settings
from ..core.logging import get_logger

logger = get_logger(__name__)


class S3FileRequest(BaseModel):
    """Request to load file from S3."""
    s3_path: str  # e.g., "s3://bucket/file.json" or just "file.json"
    table_name: Optional[str] = None


class RemoteDBRequest(BaseModel):
    """Request to connect to remote database."""
    host: str
    port: int = 5432
    database: str
    username: str
    password: str

router = APIRouter()


@router.get("/health")
async def health_check(request: Request):
    """Health check endpoint."""
    db_service = request.app.state.db_service
    db_connected = db_service.test_connection()

    return {
        "status": "healthy" if db_connected else "degraded",
        "database_connected": db_connected
    }


@router.post("/chat", response_model=ChatResponse)
async def send_message(request: Request, chat_request: ChatRequest):
    """
    Send a chat message and receive a response.
    Long-running queries are executed in background - check task_id for status.
    """
    chat_service = request.app.state.chat_service

    # Create a background task for the query
    task = task_manager.create_task()

    # Run query in background
    task_manager.run_task(
        task.id,
        chat_service.process_message,
        user_message=chat_request.message,
        conversation_id=chat_request.conversation_id
    )

    # Return immediately with task ID
    from ..schemas.chat import ChatMessage, MessageRole
    from uuid import uuid4

    return ChatResponse(
        conversation_id=chat_request.conversation_id or uuid4(),
        message=ChatMessage(
            role=MessageRole.ASSISTANT,
            content="Processing your query...",
            sql_query=None
        ),
        task_id=task.id,
        is_async=True
    )


@router.post("/chat/stream")
async def stream_chat(
    request: Request,
    chat_request: ChatRequest,
    authorization: Optional[str] = Header(None)
):
    """
    Stream a chat response using Server-Sent Events (SSE).

    Events:
    - text: {"type": "text", "content": "..."}
    - tool_start: {"type": "tool_start", "tool": "execute_sql", "query": "..."}
    - tool_result: {"type": "tool_result", "success": bool, "rows": int, ...}
    - done: {"type": "done", "queries": [...], "conversation_id": "..."}
    - error: {"type": "error", "message": "..."}
    """
    llm_service = request.app.state.llm_service
    db_service = request.app.state.db_service

    # Try to authenticate user (optional)
    user_id = None
    auth_service = get_auth_service()
    app_data = get_app_data_service()

    if authorization and auth_service:
        parts = authorization.split()
        if len(parts) == 2 and parts[0].lower() == "bearer":
            token = parts[1]
            payload = auth_service.verify_token(token)
            if payload:
                user_id = payload.get('user_id')

    # PostgreSQL conversation for persistent storage (if authenticated)
    pg_conversation_id = None
    if user_id and app_data:
        # Try to use existing conversation_id from request, or create new one
        if chat_request.conversation_id:
            # Verify user owns this conversation
            existing = app_data.get_conversation(str(chat_request.conversation_id), user_id)
            if existing:
                pg_conversation_id = str(chat_request.conversation_id)

        if not pg_conversation_id:
            # Create new conversation with first message as title
            title = chat_request.message[:50] + "..." if len(chat_request.message) > 50 else chat_request.message
            new_conv = app_data.create_conversation(user_id, title)
            if new_conv:
                pg_conversation_id = new_conv['id']

        # Save user message to PostgreSQL
        if pg_conversation_id:
            app_data.add_message(pg_conversation_id, "user", chat_request.message)

    # Get or create in-memory conversation for LLM context
    conversation = conversation_store.get_or_create(chat_request.conversation_id)

    # Get conversation history for context
    history = conversation.get_history_for_llm(max_messages=10)

    # Add user message to in-memory conversation
    conversation.add_message(role="user", content=chat_request.message)

    def generate_events():
        full_response = ""
        executed_queries = []

        try:
            schema = db_service.get_schema()

            # Get sample data for better LLM context
            sample_data = db_service.get_all_samples_for_prompt(limit_per_table=3)

            # Get database info for learning system
            db_type = getattr(db_service, 'db_type', 'unknown')
            db_id = getattr(db_service, 'database_id', db_type)

            for event in llm_service.process_with_tools_streaming(
                user_question=chat_request.message,
                schema=schema,
                execute_sql_func=db_service.execute_query,
                conversation_history=history,
                sample_data=sample_data,
                database_id=db_id,
                database_type=db_type
            ):
                # Track response text for conversation storage
                if event.get("type") == "text":
                    full_response += event.get("content", "")
                elif event.get("type") == "tool_result":
                    executed_queries.append(event)
                elif event.get("type") == "done":
                    # Use PostgreSQL conversation_id if available, else in-memory
                    final_conv_id = pg_conversation_id or str(conversation.id)
                    event["conversation_id"] = final_conv_id

                    # Store assistant response in in-memory conversation
                    conversation.add_message(
                        role="assistant",
                        content=full_response,
                        executed_queries=executed_queries
                    )

                    # Save assistant response to PostgreSQL
                    if pg_conversation_id and app_data:
                        app_data.add_message(pg_conversation_id, "assistant", full_response)

                # Format as SSE
                yield f"data: {json.dumps(event)}\n\n"

        except Exception as e:
            import traceback
            logger.error(f"Stream error: {e}")
            logger.error(f"Traceback: {traceback.format_exc()}")
            final_conv_id = pg_conversation_id or str(conversation.id)
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"
            yield f"data: {json.dumps({'type': 'done', 'queries': [], 'conversation_id': final_conv_id})}\n\n"

    return StreamingResponse(
        generate_events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"  # Disable nginx buffering
        }
    )


@router.get("/tasks/{task_id}", response_model=TaskStatusResponse)
async def get_task_status(task_id: UUID):
    """Check the status of a background task."""
    task = task_manager.get_task(task_id)

    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task {task_id} not found"
        )

    response = TaskStatusResponse(
        task_id=task.id,
        status=task.status.value,
        progress=task.progress,
        error=task.error
    )

    if task.status == TaskStatus.COMPLETED and task.result:
        response.result = task.result

    return response


@router.get("/database/info")
async def get_database_info(request: Request):
    """Get information about the connected database."""
    chat_service = request.app.state.chat_service
    return chat_service.get_database_info()


@router.get("/database/schema")
async def get_database_schema(request: Request):
    """Get the full database schema."""
    db_service = request.app.state.db_service
    schema = db_service.get_schema()

    return {
        "database_name": schema.database_name,
        "tables": [
            {
                "name": table.name,
                "schema": table.schema_name,
                "full_name": table.full_name,
                "row_count": table.row_count,
                "columns": [
                    {
                        "name": col.name,
                        "data_type": col.data_type,
                        "is_nullable": col.is_nullable,
                        "is_primary_key": col.is_primary_key,
                        "is_foreign_key": col.is_foreign_key,
                        "foreign_key_reference": col.foreign_key_reference,
                    }
                    for col in table.columns
                ]
            }
            for table in schema.tables
        ]
    }


@router.post("/database/refresh-schema")
async def refresh_schema(request: Request):
    """Refresh the cached database schema."""
    db_service = request.app.state.db_service
    schema = db_service.get_schema(refresh=True)

    return {
        "message": "Schema refreshed successfully",
        "table_count": len(schema.tables)
    }


# ============ File Upload Endpoints ============

@router.get("/database/tables")
async def get_tables(request: Request):
    """Get list of all loaded tables."""
    db_service = request.app.state.db_service
    tables = db_service.get_loaded_tables()
    return {"tables": tables}


@router.post("/database/upload")
async def upload_file(request: Request, file: UploadFile = File(...)):
    """
    Upload a JSON file to be queried.

    The file will be loaded as a new table with the filename as table name.
    """
    db_service = request.app.state.db_service

    # Validate file type
    if not file.filename or not file.filename.endswith('.json'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only JSON files are supported"
        )

    # Save file to uploads directory
    file_path = UPLOAD_DIR / file.filename

    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save file: {str(e)}"
        )

    # Load the file into DuckDB
    try:
        table_name = Path(file.filename).stem
        result = db_service.load_json_file(str(file_path), table_name)

        return {
            "message": "File uploaded and loaded successfully",
            "table_name": result["table_name"],
            "row_count": result["row_count"],
            "columns": result["columns"]
        }
    except Exception as e:
        # Clean up file on error
        try:
            file_path.unlink()
        except Exception:
            pass
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to load file: {str(e)}"
        )


@router.delete("/database/tables/{table_name}")
async def delete_table(request: Request, table_name: str):
    """Remove a loaded table."""
    db_service = request.app.state.db_service

    removed = db_service.remove_table(table_name)

    if not removed:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Table '{table_name}' not found"
        )

    return {"message": f"Table '{table_name}' removed successfully"}


# ============ S3 Endpoints ============

@router.get("/s3/files")
async def list_s3_files():
    """List JSON files in S3 bucket."""
    settings = get_settings()

    if not settings.s3_bucket:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="S3 bucket not configured"
        )

    try:
        s3 = boto3.client(
            's3',
            aws_access_key_id=settings.aws_access_key_id,
            aws_secret_access_key=settings.aws_secret_access_key,
            region_name=settings.aws_region
        )

        response = s3.list_objects_v2(Bucket=settings.s3_bucket)
        files = []

        for obj in response.get('Contents', []):
            if obj['Key'].endswith('.json'):
                files.append({
                    "name": obj['Key'],
                    "size": obj['Size'],
                    "last_modified": obj['LastModified'].isoformat()
                })

        return {"bucket": settings.s3_bucket, "files": files}

    except ClientError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"S3 error: {str(e)}"
        )


@router.post("/s3/upload")
async def upload_to_s3(file: UploadFile = File(...)):
    """Upload JSON file to S3 bucket."""
    settings = get_settings()

    if not settings.s3_bucket:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="S3 bucket not configured"
        )

    if not file.filename or not file.filename.endswith('.json'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only JSON files are supported"
        )

    try:
        s3 = boto3.client(
            's3',
            aws_access_key_id=settings.aws_access_key_id,
            aws_secret_access_key=settings.aws_secret_access_key,
            region_name=settings.aws_region
        )

        s3.upload_fileobj(file.file, settings.s3_bucket, file.filename)

        return {
            "message": "File uploaded to S3 successfully",
            "bucket": settings.s3_bucket,
            "key": file.filename,
            "s3_path": f"s3://{settings.s3_bucket}/{file.filename}"
        }

    except ClientError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"S3 upload error: {str(e)}"
        )


@router.post("/s3/load")
async def load_from_s3(request: Request, s3_request: S3FileRequest):
    """Load JSON file from S3 into DuckDB."""
    settings = get_settings()
    db_service = request.app.state.db_service

    # Check if db_service supports S3 loading
    if not hasattr(db_service, 'load_from_s3'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current database mode does not support S3 loading"
        )

    try:
        # Construct full S3 path
        if s3_request.s3_path.startswith('s3://'):
            s3_path = s3_request.s3_path
        else:
            s3_path = f"s3://{settings.s3_bucket}/{s3_request.s3_path}"

        table_name = s3_request.table_name or Path(s3_request.s3_path).stem

        result = db_service.load_from_s3(s3_path, table_name)

        return {
            "message": "File loaded from S3 successfully",
            "table_name": result["table_name"],
            "row_count": result["row_count"]
        }

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to load from S3: {str(e)}"
        )


# ============ Remote Database Connection ============

@router.post("/database/connect")
async def connect_remote_database(request: Request, db_request: RemoteDBRequest):
    """
    Connect to a remote PostgreSQL database.
    This will replace the current database connection.
    """
    import psycopg2

    try:
        # Test connection first
        conn = psycopg2.connect(
            host=db_request.host,
            port=db_request.port,
            database=db_request.database,
            user=db_request.username,
            password=db_request.password,
            sslmode='prefer',
            connect_timeout=10
        )
        conn.close()

        # Store connection info (in production, use proper session management)
        return {
            "message": "Connection successful",
            "host": db_request.host,
            "database": db_request.database,
            "status": "connected"
        }

    except psycopg2.OperationalError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Connection failed: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Connection error: {str(e)}"
        )


@router.get("/database/connections")
async def list_available_connections():
    """List available database connection options."""
    settings = get_settings()

    connections = []

    # DuckDB (local/S3)
    connections.append({
        "id": "duckdb",
        "name": "DuckDB (Local + S3)",
        "type": "duckdb",
        "description": "Query JSON files locally or from S3",
        "active": settings.db_mode == "duckdb"
    })

    # PostgreSQL (if configured)
    if settings.postgres_host:
        connections.append({
            "id": "postgres",
            "name": f"PostgreSQL ({settings.postgres_host})",
            "type": "postgres",
            "description": f"Database: {settings.postgres_database}",
            "active": settings.db_mode == "postgres"
        })

    return {"connections": connections}


@router.post("/admin/clear-learning-cache")
async def clear_learning_cache(request: Request, x_admin_key: str = Header(None)):
    """
    Clear the learned queries cache for the current database.
    Requires admin key in header: X-Admin-Key
    """
    settings = get_settings()

    # Validate admin key (use ADMIN_API_KEY env var or default)
    admin_key = getattr(settings, 'admin_api_key', None) or 'ipswich-admin-2024'
    if x_admin_key != admin_key:
        raise HTTPException(status_code=403, detail="Invalid admin key")

    app_data = get_app_data_service()
    if not app_data or not app_data.is_available:
        raise HTTPException(status_code=500, detail="App data service not available")

    db_service = request.app.state.db_service
    database_id = db_service.database_id

    deleted = app_data.clear_learned_queries(database_id)

    return {
        "success": True,
        "database_id": database_id,
        "deleted_count": deleted,
        "message": f"Cleared {deleted} learned queries for {database_id}"
    }

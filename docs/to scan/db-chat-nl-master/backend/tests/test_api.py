"""
API endpoint tests.
"""

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client():
    """Create test client."""
    from app.main import app
    with TestClient(app) as test_client:
        yield test_client


class TestHealthEndpoint:
    """Tests for the health check endpoint."""

    def test_health_endpoint_exists(self, client: TestClient):
        """Health endpoint should return a response."""
        response = client.get("/api/v1/health")
        assert response.status_code == 200

    def test_health_returns_status(self, client: TestClient):
        """Health endpoint should return status field."""
        response = client.get("/api/v1/health")
        data = response.json()
        assert "status" in data
        assert data["status"] in ["healthy", "degraded"]


class TestAuthEndpoints:
    """Tests for authentication endpoints."""

    def test_auth_status(self, client: TestClient):
        """Auth status endpoint should return availability."""
        response = client.get("/api/v1/auth/status")
        assert response.status_code == 200
        data = response.json()
        assert "available" in data
        assert "provider" in data

    def test_register_requires_email(self, client: TestClient):
        """Register should require valid email."""
        response = client.post("/api/v1/auth/register", json={
            "email": "invalid",
            "password": "test123456"
        })
        assert response.status_code == 422

    def test_register_requires_password(self, client: TestClient):
        """Register should require password."""
        response = client.post("/api/v1/auth/register", json={
            "email": "test@example.com"
        })
        assert response.status_code == 422

    def test_login_requires_credentials(self, client: TestClient):
        """Login should require email and password."""
        response = client.post("/api/v1/auth/login", json={})
        assert response.status_code == 422

    def test_me_requires_auth(self, client: TestClient):
        """Me endpoint should require authentication."""
        response = client.get("/api/v1/auth/me")
        assert response.status_code == 401


class TestConversationEndpoints:
    """Tests for conversation endpoints."""

    def test_list_conversations_requires_auth(self, client: TestClient):
        """List conversations should require authentication."""
        response = client.get("/api/v1/conversations")
        assert response.status_code == 401

    def test_create_conversation_requires_auth(self, client: TestClient):
        """Create conversation should require authentication."""
        response = client.post("/api/v1/conversations", json={"title": "Test"})
        assert response.status_code == 401


class TestChatEndpoint:
    """Tests for the chat endpoint."""

    def test_chat_requires_message(self, client: TestClient):
        """Chat endpoint should require a message."""
        response = client.post("/api/v1/chat", json={})
        assert response.status_code == 422

    def test_chat_accepts_valid_message(self, client: TestClient):
        """Chat endpoint should accept valid messages."""
        response = client.post(
            "/api/v1/chat",
            json={"message": "How many rows are in the table?"}
        )
        # Returns 200 with task_id for async processing
        assert response.status_code == 200


class TestDatabaseEndpoints:
    """Tests for database endpoints."""

    def test_schema_endpoint(self, client: TestClient):
        """Schema endpoint should return database schema."""
        response = client.get("/api/v1/database/schema")
        assert response.status_code == 200
        data = response.json()
        assert "tables" in data

    def test_tables_endpoint(self, client: TestClient):
        """Tables endpoint should return list of tables."""
        response = client.get("/api/v1/database/tables")
        assert response.status_code == 200
        data = response.json()
        assert "tables" in data

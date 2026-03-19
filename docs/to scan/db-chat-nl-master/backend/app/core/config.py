"""
Application configuration management.
Handles environment variables and application settings.
"""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Application
    app_name: str = "DB Chat NL"
    app_version: str = "1.0.0"
    debug: bool = False

    # API
    api_prefix: str = "/api/v1"
    cors_origins: list[str] = ["*"]  # Allow all origins (frontend served from same origin in prod)

    # Local JSON Data (optional - users can upload via UI)
    data_file_path: str = Field(
        default="",
        description="Path to default JSON data file (optional)"
    )

    # Anthropic Claude
    anthropic_api_key: str = Field(..., description="Anthropic API key")
    anthropic_model: str = Field(
        default="claude-opus-4-20250514",
        description="Claude model to use"
    )
    anthropic_max_tokens: int = Field(
        default=16000,
        description="Maximum tokens in response"
    )

    # Extended Thinking
    enable_extended_thinking: bool = Field(
        default=True,
        description="Enable extended thinking for better reasoning"
    )
    thinking_budget_tokens: int = Field(
        default=5000,
        description="Token budget for extended thinking"
    )

    # Query settings
    max_query_results: int = Field(
        default=1000,
        description="Maximum number of rows to return from queries"
    )

    # Database mode: "duckdb", "postgres", or "azure"
    db_mode: str = Field(
        default="duckdb",
        description="Database mode: duckdb (for JSON files), postgres (for RDS), or azure (for Azure SQL)"
    )

    # DuckDB in-memory mode (use on Heroku to avoid file lock issues)
    duckdb_in_memory: bool = Field(
        default=False,
        description="Use in-memory DuckDB instead of file-based (recommended for Heroku)"
    )

    # PostgreSQL settings (for db_mode=postgres)
    postgres_host: str = Field(default="", description="PostgreSQL host")
    postgres_port: int = Field(default=5432, description="PostgreSQL port")
    postgres_user: str = Field(default="", description="PostgreSQL user")
    postgres_password: str = Field(default="", description="PostgreSQL password")
    postgres_database: str = Field(default="", description="PostgreSQL database name")

    # Azure SQL Server settings (for db_mode=azure)
    azure_sql_server: str = Field(default="", description="Azure SQL Server host")
    azure_sql_database: str = Field(default="", description="Azure SQL database name")
    azure_sql_user: str = Field(default="", description="Azure SQL username")
    azure_sql_password: str = Field(default="", description="Azure SQL password")

    # AWS S3 settings (for storing JSON files in cloud)
    aws_access_key_id: str = Field(default="", description="AWS Access Key ID")
    aws_secret_access_key: str = Field(default="", description="AWS Secret Access Key")
    aws_region: str = Field(default="us-east-1", description="AWS Region")
    s3_bucket: str = Field(default="", description="S3 bucket for JSON files")

    # JWT Authentication settings
    jwt_secret: str = Field(
        default="change-this-in-production",
        description="Secret key for JWT token signing (use strong random value in production)"
    )

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()

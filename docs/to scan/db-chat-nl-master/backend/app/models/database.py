"""
Database metadata models.
Represents database schema structure for LLM context.
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ColumnInfo:
    """Represents a database column."""

    name: str
    data_type: str
    is_nullable: bool = True
    is_primary_key: bool = False
    is_foreign_key: bool = False
    foreign_key_reference: Optional[str] = None
    description: Optional[str] = None

    def to_schema_string(self) -> str:
        """Convert to schema representation string."""
        parts = [f"{self.name} {self.data_type}"]

        if self.is_primary_key:
            parts.append("PRIMARY KEY")
        if not self.is_nullable:
            parts.append("NOT NULL")
        if self.is_foreign_key and self.foreign_key_reference:
            parts.append(f"REFERENCES {self.foreign_key_reference}")

        return " ".join(parts)


@dataclass
class TableInfo:
    """Represents a database table with its columns."""

    name: str
    schema_name: str = "main"
    columns: list[ColumnInfo] = field(default_factory=list)
    description: Optional[str] = None
    row_count: Optional[int] = None

    @property
    def full_name(self) -> str:
        """Get table name (without schema prefix for DuckDB)."""
        return self.name

    def to_schema_string(self) -> str:
        """Convert to CREATE TABLE-like schema string."""
        columns_str = ",\n    ".join(col.to_schema_string() for col in self.columns)
        return f"CREATE TABLE {self.name} (\n    {columns_str}\n)"

    def to_compact_string(self) -> str:
        """Convert to compact schema representation."""
        columns = ", ".join(f"{c.name} ({c.data_type})" for c in self.columns)
        return f"{self.name}: {columns}"


@dataclass
class DatabaseSchema:
    """Represents the complete database schema."""

    tables: list[TableInfo] = field(default_factory=list)
    database_name: Optional[str] = None

    def to_schema_string(self) -> str:
        """Convert entire schema to string for LLM context."""
        parts = []

        if self.database_name:
            parts.append(f"-- Database: {self.database_name}")
            parts.append("")

        for table in self.tables:
            parts.append(table.to_schema_string())
            if table.description:
                parts.append(f"-- Description: {table.description}")
            if table.row_count is not None:
                parts.append(f"-- Approximate row count: {table.row_count}")
            parts.append("")

        return "\n".join(parts)

    def to_compact_string(self) -> str:
        """Convert to compact representation for shorter prompts."""
        return "\n".join(table.to_compact_string() for table in self.tables)

    def get_table(self, name: str) -> Optional[TableInfo]:
        """Get table by name."""
        for table in self.tables:
            if table.name.lower() == name.lower():
                return table
            if table.full_name.lower() == name.lower():
                return table
        return None

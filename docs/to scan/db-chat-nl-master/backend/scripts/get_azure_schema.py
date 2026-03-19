#!/usr/bin/env python3
"""Get Azure SQL schema for comparison."""

import pymssql
import json

SERVER = "sql-sa-directsql-prod-001.database.windows.net"
DATABASE = "IpswichTown_cdm"
USERNAME = "ipswichtown-ro"
PASSWORD = "L6(t3XG2wqs5"


def get_schema():
    conn = pymssql.connect(
        server=SERVER,
        user=USERNAME,
        password=PASSWORD,
        database=DATABASE,
        timeout=30
    )
    cursor = conn.cursor()

    # Get all tables
    cursor.execute("""
        SELECT TABLE_NAME
        FROM INFORMATION_SCHEMA.TABLES
        WHERE TABLE_TYPE = 'BASE TABLE'
        ORDER BY TABLE_NAME
    """)
    tables = [row[0] for row in cursor.fetchall()]

    schema = {}
    for table in tables:
        # Get columns for each table
        cursor.execute("""
            SELECT COLUMN_NAME, DATA_TYPE, IS_NULLABLE, CHARACTER_MAXIMUM_LENGTH
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_NAME = %s
            ORDER BY ORDINAL_POSITION
        """, (table,))

        columns = []
        for col_name, data_type, nullable, max_len in cursor.fetchall():
            col_info = {
                "name": col_name,
                "type": data_type,
                "nullable": nullable == "YES"
            }
            if max_len:
                col_info["max_length"] = max_len
            columns.append(col_info)

        # Get row count
        cursor.execute(f"SELECT COUNT(*) FROM [{table}]")
        row_count = cursor.fetchone()[0]

        schema[table] = {
            "columns": columns,
            "row_count": row_count
        }
        print(f"{table}: {len(columns)} columns, {row_count:,} rows")

    conn.close()
    return schema


def main():
    print("=" * 60)
    print("Azure SQL Schema")
    print("=" * 60)

    schema = get_schema()

    # Save to file
    with open("azure_schema.json", "w") as f:
        json.dump(schema, f, indent=2)

    print("\n" + "=" * 60)
    print("Schema saved to azure_schema.json")

    # Print detailed schema
    print("\n" + "=" * 60)
    print("DETAILED SCHEMA")
    print("=" * 60)

    for table, info in schema.items():
        print(f"\n### {table} ({info['row_count']:,} rows)")
        for col in info['columns'][:15]:  # First 15 columns
            nullable = "NULL" if col['nullable'] else "NOT NULL"
            print(f"  - {col['name']}: {col['type']} {nullable}")
        if len(info['columns']) > 15:
            print(f"  ... and {len(info['columns']) - 15} more columns")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Test connection to live Ipswich Town Azure SQL database."""

import sys

# Connection details
SERVER = "sql-sa-directsql-prod-001.database.windows.net"
DATABASE = "IpswichTown_cdm"
USERNAME = "ipswichtown-ro"
PASSWORD = "L6(t3XG2wqs5"


def test_with_pymssql():
    """Test using pymssql."""
    try:
        import pymssql
        print("Testing with pymssql...")

        conn = pymssql.connect(
            server=SERVER,
            user=USERNAME,
            password=PASSWORD,
            database=DATABASE,
            timeout=30
        )

        cursor = conn.cursor()

        # Test query - get tables
        cursor.execute("""
            SELECT TABLE_NAME
            FROM INFORMATION_SCHEMA.TABLES
            WHERE TABLE_TYPE = 'BASE TABLE'
            ORDER BY TABLE_NAME
        """)

        tables = cursor.fetchall()
        print(f"\nFound {len(tables)} tables:")
        for table in tables[:20]:  # First 20
            print(f"  - {table[0]}")
        if len(tables) > 20:
            print(f"  ... and {len(tables) - 20} more")

        conn.close()
        print("\n✓ Connection successful with pymssql!")
        return True

    except ImportError:
        print("pymssql not installed")
        return False
    except Exception as e:
        print(f"pymssql error: {e}")
        return False


def test_with_pyodbc():
    """Test using pyodbc."""
    try:
        import pyodbc
        print("\nTesting with pyodbc...")

        # Try different driver names
        drivers = [
            "ODBC Driver 18 for SQL Server",
            "ODBC Driver 17 for SQL Server",
            "SQL Server Native Client 11.0",
            "SQL Server"
        ]

        conn = None
        for driver in drivers:
            try:
                conn_str = (
                    f"DRIVER={{{driver}}};"
                    f"SERVER={SERVER};"
                    f"DATABASE={DATABASE};"
                    f"UID={USERNAME};"
                    f"PWD={PASSWORD};"
                    "TrustServerCertificate=yes;"
                    "Connection Timeout=30;"
                )
                conn = pyodbc.connect(conn_str)
                print(f"Connected with driver: {driver}")
                break
            except Exception as e:
                print(f"  Driver '{driver}' failed: {e}")
                continue

        if not conn:
            print("No working ODBC driver found")
            return False

        cursor = conn.cursor()

        # Test query
        cursor.execute("""
            SELECT TABLE_NAME
            FROM INFORMATION_SCHEMA.TABLES
            WHERE TABLE_TYPE = 'BASE TABLE'
        """)

        tables = cursor.fetchall()
        print(f"\nFound {len(tables)} tables")

        conn.close()
        print("✓ Connection successful with pyodbc!")
        return True

    except ImportError:
        print("pyodbc not installed")
        return False
    except Exception as e:
        print(f"pyodbc error: {e}")
        return False


def main():
    print("=" * 60)
    print("Testing Ipswich Town Live Database Connection")
    print("=" * 60)
    print(f"Server: {SERVER}")
    print(f"Database: {DATABASE}")
    print(f"User: {USERNAME}")
    print("=" * 60)

    # Try pymssql first (easier to install)
    if test_with_pymssql():
        return 0

    # Try pyodbc as fallback
    if test_with_pyodbc():
        return 0

    print("\n✗ Could not connect with any method")
    print("\nTo install pymssql:")
    print("  pip install pymssql")
    print("\nTo install pyodbc (macOS):")
    print("  brew install unixodbc freetds")
    print("  pip install pyodbc")

    return 1


if __name__ == "__main__":
    sys.exit(main())

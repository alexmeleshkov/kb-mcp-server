#!/usr/bin/env python3
"""Benchmark RDS vs Azure SQL performance."""

import time
import os
from dotenv import load_dotenv

load_dotenv()


def benchmark_rds():
    """Benchmark AWS RDS PostgreSQL."""
    import psycopg2

    print("\n" + "=" * 60)
    print("AWS RDS PostgreSQL")
    print("=" * 60)

    try:
        # Connection time
        start = time.time()
        conn = psycopg2.connect(
            host=os.getenv('POSTGRES_HOST'),
            port=os.getenv('POSTGRES_PORT', 5432),
            database=os.getenv('POSTGRES_DATABASE'),
            user=os.getenv('POSTGRES_USER'),
            password=os.getenv('POSTGRES_PASSWORD'),
            connect_timeout=30
        )
        conn_time = (time.time() - start) * 1000
        print(f"Connection time: {conn_time:.0f}ms")

        cursor = conn.cursor()

        # Query 1: Simple COUNT
        start = time.time()
        cursor.execute("SELECT COUNT(*) FROM fan")
        result = cursor.fetchone()[0]
        t1 = (time.time() - start) * 1000
        print(f"  COUNT(*) fan: {t1:.0f}ms ({result:,} rows)")

        # Query 2: COUNT ticket
        start = time.time()
        cursor.execute("SELECT COUNT(*) FROM ticket")
        result = cursor.fetchone()[0]
        t2 = (time.time() - start) * 1000
        print(f"  COUNT(*) ticket: {t2:.0f}ms ({result:,} rows)")

        # Query 3: SELECT with LIMIT
        start = time.time()
        cursor.execute("SELECT * FROM fan LIMIT 100")
        cursor.fetchall()
        t3 = (time.time() - start) * 1000
        print(f"  SELECT fan LIMIT 100: {t3:.0f}ms")

        # Query 4: GROUP BY
        start = time.time()
        cursor.execute("SELECT fan_id, COUNT(*) FROM ticket GROUP BY fan_id LIMIT 100")
        cursor.fetchall()
        t4 = (time.time() - start) * 1000
        print(f"  GROUP BY: {t4:.0f}ms")

        conn.close()
        return [t1, t2, t3, t4], conn_time

    except Exception as e:
        print(f"Error: {e}")
        return [], 0


def benchmark_azure():
    """Benchmark Azure SQL Server."""
    import pymssql

    print("\n" + "=" * 60)
    print("Azure SQL Server (Live)")
    print("=" * 60)

    try:
        # Connection time
        start = time.time()
        conn = pymssql.connect(
            server="sql-sa-directsql-prod-001.database.windows.net",
            user="ipswichtown-ro",
            password="L6(t3XG2wqs5",
            database="IpswichTown_cdm",
            timeout=30
        )
        conn_time = (time.time() - start) * 1000
        print(f"Connection time: {conn_time:.0f}ms")

        cursor = conn.cursor()

        # Query 1: Simple COUNT
        start = time.time()
        cursor.execute("SELECT COUNT(*) FROM fan")
        result = cursor.fetchone()[0]
        t1 = (time.time() - start) * 1000
        print(f"  COUNT(*) fan: {t1:.0f}ms ({result:,} rows)")

        # Query 2: COUNT ticket
        start = time.time()
        cursor.execute("SELECT COUNT(*) FROM ticket")
        result = cursor.fetchone()[0]
        t2 = (time.time() - start) * 1000
        print(f"  COUNT(*) ticket: {t2:.0f}ms ({result:,} rows)")

        # Query 3: SELECT with TOP (SQL Server syntax)
        start = time.time()
        cursor.execute("SELECT TOP 100 * FROM fan")
        cursor.fetchall()
        t3 = (time.time() - start) * 1000
        print(f"  SELECT fan TOP 100: {t3:.0f}ms")

        # Query 4: GROUP BY
        start = time.time()
        cursor.execute("SELECT TOP 100 fan_id, COUNT(*) as cnt FROM ticket GROUP BY fan_id ORDER BY cnt DESC")
        cursor.fetchall()
        t4 = (time.time() - start) * 1000
        print(f"  GROUP BY: {t4:.0f}ms")

        conn.close()
        return [t1, t2, t3, t4], conn_time

    except Exception as e:
        print(f"Error: {e}")
        return [], 0


def main():
    print("Database Performance Benchmark")
    print("Running from: Local machine")

    rds_times, rds_conn = benchmark_rds()
    azure_times, azure_conn = benchmark_azure()

    if rds_times and azure_times:
        print("\n" + "=" * 60)
        print("COMPARISON SUMMARY")
        print("=" * 60)

        queries = ["COUNT fan", "COUNT ticket", "SELECT 100", "GROUP BY"]
        print(f"{'Metric':<20} {'RDS':>12} {'Azure':>12} {'Diff':>12}")
        print("-" * 60)
        print(f"{'Connection':<20} {rds_conn:>10.0f}ms {azure_conn:>10.0f}ms {azure_conn-rds_conn:>+10.0f}ms")

        total_rds = 0
        total_azure = 0
        for i, q in enumerate(queries):
            diff = azure_times[i] - rds_times[i]
            total_rds += rds_times[i]
            total_azure += azure_times[i]
            print(f"{q:<20} {rds_times[i]:>10.0f}ms {azure_times[i]:>10.0f}ms {diff:>+10.0f}ms")

        print("-" * 60)
        print(f"{'TOTAL QUERY TIME':<20} {total_rds:>10.0f}ms {total_azure:>10.0f}ms {total_azure-total_rds:>+10.0f}ms")

        ratio = total_azure / total_rds if total_rds > 0 else 0
        print(f"\nAzure is {ratio:.1f}x {'slower' if ratio > 1 else 'faster'} than RDS")


if __name__ == "__main__":
    main()

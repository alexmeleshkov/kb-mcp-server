#!/usr/bin/env python3
"""
Smoke and regression tests for the chat API.
Tests various query types against the production API.
"""

import json
import time
import sys
from typing import Generator

import httpx

# Production API URL
API_URL = "https://www.itfcanalysis.com/api/v1"

# Test cases: (name, question, expected_behavior)
TEST_CASES = [
    # Simple counts
    ("count_fans", "How many fans are there?", "should return a number"),
    ("count_communication", "How many communication records exist?", "should return a number"),

    # Group by queries
    ("group_by_source", "Count communications by source", "should group by source column"),
    ("group_by_channel", "Show communication count by channel", "should group by channel"),

    # Filters
    ("filter_email", "How many fans have email addresses?", "should filter by email not null"),
    ("filter_date", "How many communications were sent in 2025?", "should filter by date"),

    # Aggregations
    ("top_sources", "What are the top 5 communication sources?", "should show top 5 with counts"),
    ("membership_stats", "Show membership statistics", "should show counts/stats"),

    # Joins / relationships
    ("fans_with_membership", "How many fans have memberships?", "might need join"),
    ("fans_with_tickets", "How many fans have purchased tickets?", "might need join"),

    # Specific columns
    ("list_columns", "What columns are in the communication table?", "should list columns"),
    ("sample_data", "Show me 3 sample rows from the fan table", "should show sample data"),

    # Edge cases
    ("empty_result", "How many fans are from Antarctica?", "should handle zero results"),
    ("complex_query", "What is the average number of communications per fan?", "complex aggregation"),

    # Schema exploration
    ("table_list", "What tables are available?", "should list tables"),
    ("fan_structure", "Describe the fan table structure", "should describe columns"),
]


def stream_chat(question: str, timeout: int = 120) -> Generator[dict, None, None]:
    """Send a question and stream the response."""
    with httpx.Client(timeout=timeout) as client:
        with client.stream(
            "POST",
            f"{API_URL}/chat/stream",
            json={"message": question},
            headers={"Content-Type": "application/json"}
        ) as response:
            buffer = ""
            for chunk in response.iter_text():
                buffer += chunk
                lines = buffer.split("\n")
                buffer = lines.pop()

                for line in lines:
                    if line.startswith("data: "):
                        data = line[6:].strip()
                        if data:
                            try:
                                yield json.loads(data)
                            except json.JSONDecodeError:
                                pass


def run_test(name: str, question: str, expected: str) -> dict:
    """Run a single test case."""
    print(f"\n{'='*60}")
    print(f"TEST: {name}")
    print(f"Question: {question}")
    print(f"Expected: {expected}")
    print("-" * 60)

    result = {
        "name": name,
        "question": question,
        "success": False,
        "response_text": "",
        "queries_executed": [],
        "errors": [],
        "time_seconds": 0
    }

    start_time = time.time()

    try:
        full_text = ""
        queries = []
        errors = []

        for event in stream_chat(question):
            event_type = event.get("type")

            if event_type == "text":
                full_text += event.get("content", "")
            elif event_type == "tool_result":
                query_info = {
                    "query": event.get("query", "")[:100],
                    "success": event.get("success", False),
                    "rows": event.get("rows", 0),
                    "error": event.get("error")
                }
                queries.append(query_info)
                if not query_info["success"]:
                    errors.append(query_info["error"])
            elif event_type == "error":
                errors.append(event.get("message", "Unknown error"))
            elif event_type == "done":
                break
            elif event_type == "heartbeat":
                print("  [heartbeat]")

        result["response_text"] = full_text[:500]
        result["queries_executed"] = queries
        result["errors"] = errors
        result["success"] = len(full_text) > 0 and len(errors) == 0

    except Exception as e:
        result["errors"].append(str(e))

    result["time_seconds"] = round(time.time() - start_time, 2)

    # Print result
    status = "PASS" if result["success"] else "FAIL"
    print(f"Status: {status}")
    print(f"Time: {result['time_seconds']}s")
    print(f"Queries: {len(result['queries_executed'])}")

    if result["errors"]:
        print(f"Errors: {result['errors']}")

    if result["response_text"]:
        print(f"Response preview: {result['response_text'][:200]}...")

    for q in result["queries_executed"]:
        status_icon = "OK" if q["success"] else "ERR"
        print(f"  [{status_icon}] {q['query'][:60]}... ({q['rows']} rows)")

    return result


def main():
    print("=" * 60)
    print("CHAT API SMOKE & REGRESSION TESTS")
    print(f"API: {API_URL}")
    print("=" * 60)

    # Check API health first
    try:
        response = httpx.get(f"{API_URL}/health", timeout=10)
        health = response.json()
        print(f"Health check: {health}")
    except Exception as e:
        print(f"Health check failed: {e}")
        sys.exit(1)

    results = []
    passed = 0
    failed = 0

    for name, question, expected in TEST_CASES:
        result = run_test(name, question, expected)
        results.append(result)

        if result["success"]:
            passed += 1
        else:
            failed += 1

        # Small delay between tests
        time.sleep(2)

    # Summary
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"Total: {len(results)}")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    print(f"Success rate: {passed/len(results)*100:.1f}%")

    if failed > 0:
        print("\nFailed tests:")
        for r in results:
            if not r["success"]:
                print(f"  - {r['name']}: {r['errors']}")

    # Save results
    with open("test_results.json", "w") as f:
        json.dump(results, f, indent=2)
    print("\nResults saved to test_results.json")

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())

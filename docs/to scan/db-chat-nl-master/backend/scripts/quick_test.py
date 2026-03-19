#!/usr/bin/env python3
"""Quick test for chat API."""

import json
import time
import httpx

API_URL = "https://www.itfcanalysis.com/api/v1"

def test_query(question: str) -> dict:
    """Send a question and get the response."""
    print(f"\n{'='*60}")
    print(f"Question: {question}")
    print("-" * 60)

    start = time.time()
    full_text = ""
    queries = []
    errors = []

    try:
        with httpx.Client(timeout=180) as client:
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
                                    event = json.loads(data)
                                    event_type = event.get("type")

                                    if event_type == "text":
                                        full_text += event.get("content", "")
                                    elif event_type == "tool_result":
                                        q = {
                                            "query": event.get("query", "")[:80],
                                            "success": event.get("success"),
                                            "rows": event.get("rows", 0),
                                            "error": event.get("error")
                                        }
                                        queries.append(q)
                                        if not q["success"]:
                                            errors.append(q["error"])
                                        print(f"  SQL: {q['query']}...")
                                        print(f"  Result: {'OK' if q['success'] else 'ERR'} ({q['rows']} rows)")
                                    elif event_type == "error":
                                        errors.append(event.get("message"))
                                    elif event_type == "heartbeat":
                                        print("  [heartbeat]")
                                    elif event_type == "done":
                                        break
                                except json.JSONDecodeError:
                                    pass
    except Exception as e:
        errors.append(str(e))

    elapsed = time.time() - start
    success = len(full_text) > 0 and len(errors) == 0

    print(f"\nTime: {elapsed:.1f}s")
    print(f"Status: {'PASS' if success else 'FAIL'}")
    if errors:
        print(f"Errors: {errors}")
    if full_text:
        print(f"Response: {full_text[:300]}...")

    return {"success": success, "time": elapsed, "errors": errors}


# Run quick tests
print("=" * 60)
print("QUICK SMOKE TEST")
print("=" * 60)

# Health check
r = httpx.get(f"{API_URL}/health", timeout=10)
print(f"Health: {r.json()}")

results = []

# Test 1: Simple count
results.append(test_query("How many fans are there?"))

# Test 2: Group by
results.append(test_query("Count communications by source"))

# Test 3: Sample data
results.append(test_query("Show me 3 rows from the communication table"))

# Summary
print("\n" + "=" * 60)
print("SUMMARY")
print("=" * 60)
passed = sum(1 for r in results if r["success"])
print(f"Passed: {passed}/{len(results)}")

"""
Safe CLI diagnostic script to verify live PostgreSQL, LiveKit, and Sarvam AI connectivity.

Usage:
    cd backend
    .\.venv\Scripts\python.exe -m scripts.check_integrations
    .\.venv\Scripts\python.exe -m scripts.check_integrations --json
"""

import argparse
import asyncio
import json
import sys

from app.services.diagnostics import run_live_diagnostics


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verify BridgeTalk AI database and external service connectivity."
    )
    parser.add_argument(
        "--json", action="store_true", help="Output structured JSON report"
    )
    args = parser.parse_args()

    results = asyncio.run(run_live_diagnostics())

    if args.json:
        print(json.dumps([r.to_dict() for r in results], indent=2))
    else:
        print("\nBridgeTalk AI — Service Connection Diagnostics")
        print("=" * 72)
        for item in results:
            lat = f" ({item.latency_ms}ms)" if item.latency_ms is not None else ""
            print(f"[{item.status:23}] {item.service}{lat}")
            print(f"    {item.detail}")
        print("=" * 72)

    has_failure = any(item.status == "FAILED" for item in results)
    return 1 if has_failure else 0


if __name__ == "__main__":
    sys.exit(main())

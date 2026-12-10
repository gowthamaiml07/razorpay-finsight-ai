import json
import sys

import httpx

BASE_URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8010"


def main() -> int:
    checks = ["/health", "/api/v1/health", "/api/v1/config"]
    for path in checks:
        response = httpx.get(f"{BASE_URL}{path}", timeout=5.0)
        response.raise_for_status()
        payload = response.json()
        print(f"PASS {path} {json.dumps(payload, separators=(',', ':'))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

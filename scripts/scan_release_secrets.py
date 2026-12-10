"""Report likely credential locations without printing candidate secret values."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATTERNS = {
    "google-api-key": re.compile(r"AIza[0-9A-Za-z_-]{35}"),
    "github-token": re.compile(r"(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{50,})"),
    "private-key": re.compile(r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----"),
    "cloud-database-password": re.compile(r"postgres(?:ql)?(?:\+psycopg)?://[^:\s]+:[^@\s]+@[^/\s]*(?:neon\.tech|supabase\.co)"),
    "supabase-secret": re.compile(r"sb_secret_[A-Za-z0-9_-]{20,}"),
}
SKIP = {"node_modules", ".venv", ".next", ".git", "__pycache__", ".pytest_cache", "storage"}
SUFFIXES = {".py", ".ts", ".tsx", ".js", ".mjs", ".md", ".json", ".yaml", ".yml", ".ini"}


def main():
    count = 0
    for root in (ROOT / name for name in ("backend/app", "backend/alembic", "frontend/app", "frontend/components", "frontend/lib", "scripts", "docs")):
        for file in root.rglob("*"):
            if not file.is_file() or file.suffix not in SUFFIXES or SKIP.intersection(file.relative_to(ROOT).parts):
                continue
            for number, line in enumerate(file.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                for label, pattern in PATTERNS.items():
                    if pattern.search(line):
                        count += 1
                        print(f"{file.relative_to(ROOT)}:{number} {label}")
    print(f"candidate_count={count}")
    return min(count, 1)


if __name__ == "__main__":
    raise SystemExit(main())

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from app.db.session import SessionLocal
from app.services.data_generation.config import DEFAULT_SEED, RUN_KEY
from app.services.data_generation.generator import DatasetGenerator


def parse_anchor(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate deterministic synthetic FinSight data in PostgreSQL.")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--run-key", default=RUN_KEY)
    parser.add_argument("--anchor-date", default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--replace-generated", action="store_true")
    parser.add_argument("--yes", action="store_true", help="Explicit confirmation required with --replace-generated.")
    args = parser.parse_args()

    if args.replace_generated and not args.yes:
        parser.error("--replace-generated requires --yes to confirm replacement of generated records.")

    db = SessionLocal()
    try:
        generator = DatasetGenerator(
            db,
            seed=args.seed,
            run_key=args.run_key,
            anchor_date=parse_anchor(args.anchor_date),
            dry_run=args.dry_run,
            replace_generated=args.replace_generated,
        )
        result = generator.generate()
    finally:
        db.close()

    if not args.dry_run:
        manifest_path = ROOT / "data" / "manifests" / "dataset_manifest.json"
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
        print(f"manifest={manifest_path.relative_to(ROOT).as_posix()}")

    print(f"run_key={result['run_key']}")
    print(f"dry_run={str(result['dry_run']).lower()}")
    for name, count in result["counts"].items():
        print(f"{name}={count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

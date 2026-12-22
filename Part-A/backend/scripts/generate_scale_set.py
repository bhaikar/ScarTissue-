from __future__ import annotations
import argparse
import hashlib
import json
import random
from datetime import date, timedelta
from pathlib import Path


def generate(count: int = 100) -> dict:
    rng = random.Random(20261114)
    incidents = []
    for number in range(200, 200 + count):
        day = date(2026, 2, 1) + timedelta(days=number - 200)
        service = rng.choice(["checkout", "orders", "catalog", "identity"])
        retries = rng.choice([2, 3, 5, 8, 20])
        incidents.append({
            "incident_id": f"INC-{number}", "service": service, "environment": "prod", "severity": rng.choice(["low", "medium", "high"]),
            "started_at": f"{day}T10:00:00Z", "resolved_at": f"{day}T11:00:00Z",
            "symptoms": ["latency increase", "intermittent errors"], "metrics": {"retry_attempts": retries, "error_rate": rng.randint(1, 12)},
            "deployment": {"id": f"deploy-{number}", "change": "synthetic template"},
            "logs": "\n".join(["synthetic event"] * 8), "diagnostic_evidence": ["synthetic scale evidence"],
            "attempts": [{"action": "Collect evidence", "outcome": "SUCCEEDED", "verification": "synthetic verification"}],
            "confirmed_root_cause": "retry amplification" if retries > 5 else "unknown", "verified_resolution": "synthetic resolution",
            "applicability_conditions": ["synthetic scale case"], "contradiction_conditions": ["no matching signal"], "preventive_action": "synthetic review",
        })
    return {"incidents": incidents}

def rendered(data: dict) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parents[1] / "fixtures" / "incidents_scale.json")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    expected = rendered(generate())
    if args.check:
        actual = args.out.read_text(encoding="utf-8") if args.out.exists() else ""
        if actual != expected:
            print(f"mismatch: {args.out}")
            return 1
        print(f"ok: {args.out} sha256={hashlib.sha256(actual.encode()).hexdigest()}")
        return 0
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(expected, encoding="utf-8")
    print(f"wrote: {args.out} sha256={hashlib.sha256(expected.encode()).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

from __future__ import annotations
import argparse, json
from hindsight_client import Hindsight
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from app.rendering import render_postmortem

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures" / "incidents.json"
RESULTS = Path(__file__).resolve().parent / "_seed_output.json"


def documents() -> list[dict[str, Any]]:
    data = json.loads(FIXTURES.read_text(encoding="utf-8"))
    out = []
    for incident in data["incidents"]:
        out.append({"document_id": f"seed:{incident['incident_id']}:postmortem", "content": render_postmortem(incident), "timestamp": incident["resolved_at"], "metadata": {"incident_id": incident["incident_id"], "service": incident["service"], "environment": incident["environment"], "record_kind": "postmortem"}, "tags": ["org:demo", f"service:{incident['service']}", "env:prod"]})
    return out


def validate_bank(bank: str) -> None:
    if bank != "scar-tissue-golden":
        raise ValueError("seed refuses any bank other than scar-tissue-golden")


def run(client=None, *, bank: str = "scar-tissue-golden", live: bool = False) -> int:
    validate_bank(bank)
    docs = documents()
    result = {"bank": bank, "live": live, "documents": [{k: d[k] for k in ("document_id", "timestamp", "metadata", "tags")} for d in docs]}
    if live:
        if client is None:
            raise ValueError("live mode requires an injected client")
        result["retained"] = [client.retain(bank_id=bank, content=d["content"], timestamp=d["timestamp"], document_id=d["document_id"], metadata=d["metadata"], tags=d["tags"], retain_async=False) for d in docs]
    else:
        print(f"DRY RUN: {len(docs)} documents for {bank}")
    RESULTS.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    return 0


def main(client=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bank", default="scar-tissue-golden")
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    try:
        return run(client, bank=args.bank, live=args.live)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc

if __name__ == "__main__": raise SystemExit(main())

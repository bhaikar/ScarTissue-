from __future__ import annotations
import argparse, json
from pathlib import Path
from typing import Any

from app.history import FIXTURES, seed_documents

RESULTS = Path(__file__).resolve().parent / "_seed_output.json"


def documents() -> list[dict[str, Any]]:
    return [doc.model_dump(mode="json") for doc in seed_documents(FIXTURES)]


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

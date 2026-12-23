from __future__ import annotations
import argparse, json, time
from pathlib import Path

RESULTS = Path(__file__).resolve().parent / "_reset_output.json"


def validate_banks(target: str, golden: str) -> None:
    if target != "scar-tissue-demo":
        raise ValueError("reset refuses any target other than scar-tissue-demo")
    if golden != "scar-tissue-golden":
        raise ValueError("reset refuses any golden bank other than scar-tissue-golden")


def run(client=None, *, target: str = "scar-tissue-demo", golden: str = "scar-tissue-golden", live: bool = False, yes_delete: bool = False) -> int:
    validate_banks(target, golden)
    if live and not yes_delete:
        raise ValueError("live mode requires yes_delete")
    result = {"target": target, "golden": golden, "live": live, "deleted_golden": False}
    started = time.perf_counter()
    if live:
        if client is None:
            raise ValueError("live mode requires an injected client")
        from app.integrations.bank_reset import reset_demo
        reset_demo(client, golden=golden, target=target, confirmed=yes_delete)
        result["verified"] = True
    result["elapsed_ms"] = round((time.perf_counter() - started) * 1000, 2)
    RESULTS.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print("DRY RUN: would delete scar-tissue-demo and clone scar-tissue-golden" if not live else "reset complete")
    return 0


def reset(client=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", default="scar-tissue-demo")
    parser.add_argument("--golden", default="scar-tissue-golden")
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--yes-delete", action="store_true")
    args = parser.parse_args()
    try:
        return run(client, target=args.target, golden=args.golden, live=args.live, yes_delete=args.yes_delete)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc

if __name__ == "__main__": raise SystemExit(reset())

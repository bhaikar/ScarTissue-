"""Staged provider checks. Print a zero-call plan unless --live is explicit."""
from __future__ import annotations

import argparse
import asyncio
import uuid
import json
import os
import sys
import re
import time
from pathlib import Path
from typing import Any, Callable

from dotenv import load_dotenv

SCRIPT_ROOT = Path(__file__).resolve().parents[1]
if str(SCRIPT_ROOT) not in sys.path:
    sys.path.insert(0, str(SCRIPT_ROOT))

from hindsight_client import Hindsight

from app.contracts import Incident, MemoryDocument
from app.integrations.hindsight_memory import HindsightMemoryService
from app.integrations.llm_client import GroqDiagnosisClient
from scripts.model_comparison import run_model, rank_models
from scripts.diagnosis_check import check_diagnosis
from app.history import historical, seed_documents

RESULTS = Path(__file__).resolve().parents[2] / "eval" / "results"
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "incidents.json"
MODELS = ["openai/gpt-oss-120b", "qwen/qwen3-32b"]
MISSION = "Organizational memory for production incident response. Remember what was observed, what was tried, what failed, what succeeded, and under which conditions each lesson applies or does not apply."
RETAIN_MISSION = "Extract each incident as discrete facts. Keep the outcome attached to every action: record failed remediations explicitly as failed, including the measured worsening, and never merge them into success. Preserve incident ID, service, root cause, applicability conditions and contradicting conditions as separate facts. Do not generalize a lesson beyond its stated conditions."
DEFAULT_CAPS = {"bake_off": 42, "smoke": 6, "seed": 16, "diagnose": 5}
BAKE_OFF_CALLS_PER_MODEL = 20
SMOKE_BANK = "scar-tissue-smoke-test"
SMOKE_INCIDENT_ID = "INC-SMOKE-001"
SMOKE_DOCUMENT_ID = "smoke:INC-SMOKE-001:postmortem"
SMOKE_CONTENT = "Incident INC-SMOKE-001: Increasing the DB pool FAILED and made database CPU worse. Disabling retries and rollback SUCCEEDED."
SCENARIO_MAP = {
    "retry amplification": ["INC-017"],
    "similar retry pattern in another service": ["INC-024"],
    "lock contention": ["INC-023"],
    "certificate expiry": ["INC-029"],
    "cache stampede": ["INC-030"],
    "resource limits": ["INC-032"],
    "fix that looked successful but failed": ["INC-034"],
    "engineer correction": ["INC-031"],
    "insufficient evidence": ["INC-040"],
}


def plan(stage: str, cap: int, pause: float, bank: str, *,
         models=None, samples=BAKE_OFF_CALLS_PER_MODEL, temporary=False) -> dict[str, Any]:
    if stage == "smoke":
        bank = SMOKE_BANK + "-<fresh-id>"
        calls = {"groq_max": 0, "hindsight_max": 6}
    elif stage == "bake_off":
        models = MODELS if models is None else models
        if not models or len(set(models)) != len(models) or samples < 1 or pause < 0:
            raise ValueError("Provide distinct models, positive sample count and nonnegative pause")
        planned = samples * len(models)
        groq_max = planned + len(models)
        calls = {"groq_planned": planned, "groq_max": groq_max, "groq_worst_case": groq_max, "hindsight_max": 0}
    elif stage == "seed":
        calls = {"groq_max": 0, "hindsight_max": 16}
    else:
        if temporary:
            bank = "scar-tissue-phase2-<fresh-id>"
        calls = {"groq_max": 4, "hindsight_max": 6 if temporary else 1}
    result = {"stage": stage, "live_required": True, "call_cap": cap, "pause_seconds": pause, "bank": bank, **calls}
    result["estimated_worst_case"] = calls.get("groq_worst_case", calls.get("groq_max", 0)) + calls.get("hindsight_max", 0)
    if stage == "bake_off":
        result.update(models=models, calls_per_model=samples, numbered_plan=[
            f"1. Run {samples} memory-off samples per model on the same rotating cases",
            "2. Allow one format change per model after a schema capability rejection",
            f"3. Pause {pause} seconds between samples and rank completed runs",
        ])
    if stage == "smoke":
        result["calls"] = ["1. create_bank with mission and retain_mission", "2. retain one document", "3. re-retain same document_id", "4. list documents", "5. recall", "6. optional cleanup of this fresh bank"]
        result["retain_content"] = SMOKE_CONTENT
    if stage == "seed":
        ids = [x["incident_id"] for x in historical()]
        result.update({"mission_text": MISSION, "retain_mission_text": RETAIN_MISSION, "create_calls": 1, "initial_retain_count": len(ids), "idempotency_retain_count": 2, "retain_count": len(ids) + 2, "incident_ids": ids, "scenario_map": SCENARIO_MAP})
    if stage == "diagnose":
        result["bank_source"] = ("fresh bank, two batch writes, document check, recall, cleanup"
                                 if temporary else "--bank argument or HINDSIGHT_BANK_ID, read only")
    return result


def construct_bakeoff_client() -> GroqDiagnosisClient:
    # The gate counts each request; SDK retries must not create uncounted HTTP attempts.
    return GroqDiagnosisClient(max_retries=0)


def validate_stage_bank(stage: str, bank: str) -> None:
    if stage == "smoke" and bank != SMOKE_BANK:
        raise ValueError("smoke stage only permits scar-tissue-smoke-test")
    if stage == "smoke" and bank in {"scar-tissue-golden", "scar-tissue-demo"}:
        raise ValueError("smoke stage refuses golden and demo banks")


def validate_delete_bank(stage: str, bank: str) -> None:
    if stage != "smoke" or bank != SMOKE_BANK:
        raise ValueError("delete_bank is only permitted for scar-tissue-smoke-test in smoke stage")


def redact_message(message: str) -> str:
    return re.sub(r"(?:gsk_|hsk_)[A-Za-z0-9_-]+|Bearer\s+\S+", "[REDACTED]", message)


def require_confirmation(count: int, yes: bool) -> None:
    if yes:
        return
    if input(f"About to retain {count} documents. Type yes to continue: ").strip().lower() != "yes":
        raise SystemExit("retention not confirmed")


def verify_smoke(client, counted, *, cleanup=False) -> dict:
    # Never reuse or remove an existing named demo, golden or smoke bank.
    name = f"{SMOKE_BANK}-{uuid.uuid4().hex}"
    doc = MemoryDocument(
        document_id=SMOKE_DOCUMENT_ID, content=SMOKE_CONTENT,
        timestamp="2026-01-01T00:00:00Z", metadata={"incident_id": SMOKE_INCIDENT_ID},
        tags=["org:demo", "service:checkout", "env:prod"],
    )
    counted(lambda: client.create_bank(name, mission=MISSION, retain_mission=RETAIN_MISSION))
    try:
        memory = HindsightMemoryService(client, bank_id=name)
        for _ in range(2):
            counted(lambda: memory.retain(doc))
        # Use the same loop as the synchronous SDK's retained HTTP session.
        listing = counted(lambda: asyncio.get_event_loop().run_until_complete(
            client.documents.list_documents(name, limit=2)
        ))
        unique = listing.total == 1 and [d.id for d in listing.items] == [doc.document_id]
        current = Incident.model_validate(next(i for i in historical() if i["incident_id"] == "INC-017"))
        facts = counted(lambda: memory.recall(current))
        linked = [fact for fact in facts if fact.document_id == doc.document_id]
        failed = any("pool" in f.text.lower() and any(
            word in f.text.lower() for word in ("fail", "worse", "worsen")
        ) for f in linked)
        return {"bank": name, "unique_document": unique, "linked_facts": len(linked),
                "failed_outcome_preserved": failed, "verified": unique and failed}
    finally:
        if cleanup:
            validate_delete_bank("smoke", SMOKE_BANK)
            counted(lambda: client.delete_bank(name))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=["bake_off", "smoke", "seed", "diagnose"], required=True)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--yes", action="store_true")
    parser.add_argument("--cleanup", action="store_true", help="Delete only this run's temporary smoke bank")
    parser.add_argument("--temporary", action="store_true",
                        help="Seed twice and delete only this fresh diagnosis bank")
    parser.add_argument("--cap", type=int)
    parser.add_argument("--pause", type=float, default=3.0)
    parser.add_argument("--bank", default=None)
    parser.add_argument("--calls-per-model", type=int, default=BAKE_OFF_CALLS_PER_MODEL)
    parser.add_argument("--models", nargs="+", default=MODELS)
    args = parser.parse_args()
    load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False)
    required = ["LLM_API_KEY", "LLM_MODEL"] if args.stage == "bake_off" else (["HINDSIGHT_API_URL", "HINDSIGHT_API_KEY"] if args.stage in {"smoke", "seed", "diagnose"} else [])
    if args.temporary and (args.stage != "diagnose" or args.bank):
        parser.error("--temporary requires diagnose without --bank")
    if args.pause < 0:
        parser.error("pause must be nonnegative")
    if args.stage == "diagnose":
        required += ["LLM_API_KEY", "LLM_MODEL"]
    missing = [name for name in required if not os.environ.get(name)]
    print(json.dumps({"configured": {name: bool(os.environ.get(name)) for name in required}}))
    if missing and args.live:
        raise SystemExit("Missing required configuration: " + ", ".join(missing))
    bank = args.bank or os.environ.get("HINDSIGHT_BANK_ID", "scar-tissue-golden")
    if args.stage == "smoke":
        bank = SMOKE_BANK
    validate_stage_bank(args.stage, bank)
    if args.stage == "bake_off":
        planned = args.calls_per_model * len(args.models)
        worst_case = planned + len(args.models)
        cap = args.cap if args.cap is not None else worst_case
        if cap < worst_case:
            raise SystemExit("call cap cannot be below printed worst-case estimate")
        specification = plan(args.stage, cap, args.pause, bank,
                             models=args.models, samples=args.calls_per_model)
    else:
        cap = args.cap if args.cap is not None else (10 if args.temporary else DEFAULT_CAPS[args.stage])
        if cap < plan(args.stage, cap, args.pause, bank, temporary=args.temporary)["estimated_worst_case"]:
            raise SystemExit("call cap cannot be below printed worst-case estimate")
        specification = plan(args.stage, cap, args.pause, bank, temporary=args.temporary)
    print(json.dumps(specification, indent=2))
    if not args.live:
        print("DRY RUN: zero network calls")
        return 0

    RESULTS.mkdir(parents=True, exist_ok=True)
    used = 0
    output: dict[str, Any] = {"stage": args.stage, "completed": [], "calls": 0, "timings_ms": [], "response_modes": []}

    def counted(fn: Callable[[], Any]) -> Any:
        nonlocal used
        used += 1
        if used > cap:
            raise RuntimeError("Hindsight/Groq call cap exceeded")
        started = time.perf_counter()
        try:
            return fn()
        finally:
            output["calls"] = used
            output["timings_ms"].append(round((time.perf_counter() - started) * 1000, 2))

    try:
        if args.stage == "bake_off":
            reports = []
            output = {"stage": args.stage, "completed": [], "calls": 0, "models": reports}
            for model in args.models:
                client = construct_bakeoff_client()
                client.model = model
                try:
                    reports.append(run_model(client, args.calls_per_model, args.pause))
                finally:
                    output["calls"] += client.requests
                    client.client.close()
            output["ranking"] = rank_models(reports)
            if any(r["attempts"] < r["requested"] or not r["valid"] for r in reports):
                raise RuntimeError("Incomplete or unusable comparison")
        elif args.stage == "smoke":
            client = Hindsight(os.environ["HINDSIGHT_API_URL"], os.environ["HINDSIGHT_API_KEY"], timeout=30.0, max_attempts=1)
            try:
                require_confirmation(2, args.yes)
                output["result"] = verify_smoke(client, counted, cleanup=args.cleanup)
                if not output["result"]["verified"]:
                    raise RuntimeError("Smoke checks failed")
            finally:
                client.close()
        elif args.stage == "seed":
            client = Hindsight(os.environ["HINDSIGHT_API_URL"], os.environ["HINDSIGHT_API_KEY"], timeout=30.0, max_attempts=1)
            try:
                counted(lambda: client.create_bank("scar-tissue-golden", mission=MISSION, retain_mission=RETAIN_MISSION))
                docs = seed_documents()
                require_confirmation(len(docs) + 2, args.yes)
                service = HindsightMemoryService(client, bank_id="scar-tissue-golden")
                for doc in docs + docs[:2]:
                    counted(lambda doc=doc: service.retain(doc))
            finally:
                client.close()
        else:
            if args.temporary:
                require_confirmation(len(seed_documents()) * 2, args.yes)
            model = GroqDiagnosisClient(max_retries=0)
            client = Hindsight(os.environ["HINDSIGHT_API_URL"], os.environ["HINDSIGHT_API_KEY"],
                               timeout=120.0, max_attempts=1)
            try:
                check_diagnosis(client, model, output, counted, bank=bank,
                                temporary=args.temporary, pause=args.pause,
                                mission=MISSION, retain_mission=RETAIN_MISSION)
            finally:
                output["hindsight_calls"] = used
                output["groq_calls"] = model.requests
                output["calls"] = used + model.requests
                output["hindsight_timings_ms"] = output.pop("timings_ms")
                output.pop("response_modes")
                model.client.close()
                client.close()
        output["completed"].append(args.stage)
        return_code = 0
    except Exception as exc:
        output["error_type"] = type(exc).__name__
        cause = exc.__cause__ or exc
        output["provider_status"] = getattr(cause, "status_code", getattr(cause, "status", None))
        return_code = 2
    finally:
        name = {"bake_off": "model_comparison.json", "diagnose": "diagnose_latest.json"}.get(
            args.stage, f"live_gate_{args.stage}.json"
        )
        (RESULTS / name).write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in output.items() if k != "records"}, indent=2))
    return return_code


if __name__ == "__main__":
    raise SystemExit(main())

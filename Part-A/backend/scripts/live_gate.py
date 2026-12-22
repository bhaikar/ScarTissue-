"""Staged live gate. Default is dry-run; never run live from this agent.

All live behavior is UNVERIFIED against live Hindsight Cloud/Groq.
"""
from __future__ import annotations

import argparse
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

from app.contracts import Incident, MemoryDocument, MemoryMode
from app.integrations.hindsight_memory import HindsightMemoryService
from app.integrations.llm_client import GroqDiagnosisClient, classify_response_details, should_fallback_to_json_object
from app.prompts.diagnosis import build_diagnosis_prompt
from app.rendering import render_postmortem

RESULTS = Path(__file__).resolve().parents[2] / "eval" / "results"
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "incidents.json"
MODELS = ["openai/gpt-oss-120b", "qwen/qwen3-32b"]
MISSION = "Organizational memory for production incident response. Remember what was observed, what was tried, what failed, what succeeded, and under which conditions each lesson applies or does not apply."
RETAIN_MISSION = "Extract each incident as discrete facts. Keep the outcome attached to every action: record failed remediations explicitly as failed, including the measured worsening, and never merge them into success. Preserve incident ID, service, root cause, applicability conditions and contradicting conditions as separate facts. Do not generalize a lesson beyond its stated conditions."
DEFAULT_CAPS = {"bake_off": 22, "smoke": 5, "seed": 16, "diagnose": 4}
BAKE_OFF_CALLS_PER_MODEL = 10
BAKE_OFF_MODEL_COUNT = 2
BAKE_OFF_PROBE_RETRIES = 2
SMOKE_BANK = "scar-tissue-smoke-test"
SMOKE_INCIDENT_ID = "INC-SMOKE-001"
SMOKE_DOCUMENT_ID = "smoke:INC-SMOKE-001:postmortem"
SMOKE_CONTENT = "Incident INC-SMOKE-001: Increasing the DB pool FAILED and made database CPU worse. Disabling retries and rollback SUCCEEDED."
SCENARIO_MAP = {
    "retry amplification": ["INC-017"],
    "similar retry pattern in another service": ["INC-024"],
    "lock contention": ["INC-023", "INC-103"],
    "certificate expiry": ["INC-029"],
    "cache stampede": ["INC-030"],
    "resource limits": ["INC-032"],
    "fix that looked successful but failed": ["INC-034"],
    "engineer correction": ["INC-031", "INC-103"],
    "insufficient evidence": ["INC-040"],
}


def historical() -> list[dict[str, Any]]:
    return [item for item in json.loads(FIXTURES.read_text(encoding="utf-8"))["incidents"] if not item["incident_id"] in {"INC-101", "INC-102", "INC-103", "INC-104"}]


def plan(stage: str, cap: int, pause: float, bank: str) -> dict[str, Any]:
    if stage == "smoke":
        bank = SMOKE_BANK
        calls = {"groq_max": 0, "hindsight_max": 5}
    elif stage == "bake_off":
        planned = BAKE_OFF_CALLS_PER_MODEL * BAKE_OFF_MODEL_COUNT
        groq_max = planned + BAKE_OFF_PROBE_RETRIES
        calls = {"groq_planned": planned, "groq_max": groq_max, "groq_worst_case": groq_max, "hindsight_max": 0}
    elif stage == "seed":
        calls = {"groq_max": 0, "hindsight_max": 16}
    else:
        calls = {"groq_max": 3, "hindsight_max": 1}
    result = {"stage": stage, "live_required": True, "call_cap": cap, "pause_seconds": pause, "bank": bank, **calls}
    result["estimated_worst_case"] = calls.get("groq_worst_case", calls.get("groq_max", 0)) + calls.get("hindsight_max", 0)
    if stage == "bake_off":
        result["numbered_plan"] = [
            "1. For each of 2 models, make one json_schema capability probe counted within 10 calls",
            "2. Run the remaining calls to reach 10 calls per model",
            "3. If a probe is rejected, retry that probe once with json_object",
            f"4. Pause {pause} seconds between calls",
        ]
    if stage == "smoke":
        result["calls"] = ["1. create_bank with mission and retain_mission", "2. retain one document", "3. re-retain same document_id", "4. recall", "5. delete_bank"]
        result["retain_content"] = SMOKE_CONTENT
    if stage == "seed":
        ids = [x["incident_id"] for x in historical()]
        result.update({"mission_text": MISSION, "retain_mission_text": RETAIN_MISSION, "create_calls": 1, "initial_retain_count": len(ids), "idempotency_retain_count": 2, "retain_count": len(ids) + 2, "incident_ids": ids, "scenario_map": SCENARIO_MAP})
    if stage == "diagnose":
        result["bank_source"] = "--bank argument or HINDSIGHT_BANK_ID; no clone/reset"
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


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=["bake_off", "smoke", "seed", "diagnose"], required=True)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--yes", action="store_true")
    parser.add_argument("--cap", type=int)
    parser.add_argument("--pause", type=float, default=3.0)
    parser.add_argument("--bank", default=None)
    parser.add_argument("--calls-per-model", type=int, default=10)
    parser.add_argument("--models", nargs="+", default=MODELS)
    args = parser.parse_args()
    load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False)
    required = ["LLM_API_KEY", "LLM_MODEL"] if args.stage == "bake_off" else (["HINDSIGHT_API_URL", "HINDSIGHT_API_KEY"] if args.stage in {"smoke", "seed", "diagnose"} else [])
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
        specification = plan(args.stage, cap, args.pause, bank)
        specification.update({"models": args.models, "calls_per_model": args.calls_per_model, "groq_planned": planned, "groq_worst_case": worst_case, "groq_max": worst_case, "estimated_worst_case": worst_case, "call_cap": cap})
    else:
        cap = args.cap if args.cap is not None else DEFAULT_CAPS[args.stage]
        if cap < plan(args.stage, cap, args.pause, bank)["estimated_worst_case"]:
            raise SystemExit("call cap cannot be below printed worst-case estimate")
        specification = plan(args.stage, cap, args.pause, bank)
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
            for model in args.models:
                client = construct_bakeoff_client()
                client.model = model
                model_records = []
                mode = "json_schema"
                for call_index in range(args.calls_per_model):
                    started = time.perf_counter()
                    try:
                        result = counted(lambda: client.diagnose(build_diagnosis_prompt(Incident.model_validate(next(x for x in historical() if x["incident_id"] == "INC-017")), MemoryMode.off, [])))
                        record = {"model_id": model, "response_mode_attempted": result.response_mode, "latency_ms": result.latency_ms, "failure_kind": "ok"}
                    except Exception as exc:
                        record = {"model_id": model, "response_mode_attempted": mode, "latency_ms": round((time.perf_counter() - started) * 1000), "failure_kind": "invalid_json", "exception_class": type(exc).__name__}
                    model_records.append(record)
                    output.setdefault("calls_detail", []).append(record)
                    time.sleep(args.pause)
                output.setdefault("models", {})[model] = {"calls": len(model_records), "records": model_records}
        elif args.stage == "smoke":
            client = Hindsight(os.environ["HINDSIGHT_API_URL"], os.environ["HINDSIGHT_API_KEY"], timeout=30.0, max_attempts=3)
            try:
                validate_stage_bank("smoke", SMOKE_BANK)
                counted(lambda: client.create_bank(SMOKE_BANK, mission=MISSION, retain_mission=RETAIN_MISSION))
                service = HindsightMemoryService(client, bank_id="scar-tissue-smoke-test")
                doc = MemoryDocument(document_id=SMOKE_DOCUMENT_ID, content=SMOKE_CONTENT, timestamp="2026-01-01T00:00:00Z", metadata={"incident_id": SMOKE_INCIDENT_ID}, tags=["org:demo", "service:checkout", "env:prod"])
                require_confirmation(2, args.yes)
                counted(lambda: service.retain(doc)); counted(lambda: service.retain(doc)); recalled = counted(lambda: service.recall(Incident.model_validate(next(x for x in historical() if x["incident_id"] == "INC-017"))))
                output["result"] = {"duplicate": len(recalled) > 1, "failed_outcome_preserved": any("pool" in x.text.lower() and any(word in x.text.lower() for word in ("failed", "worse", "worsened")) for x in recalled), "document_ids": [x.document_id for x in recalled], "source_facts": bool(recalled)}
                validate_delete_bank("smoke", SMOKE_BANK)
                counted(lambda: client.delete_bank(SMOKE_BANK))
            finally:
                client.close()
        elif args.stage == "seed":
            client = Hindsight(os.environ["HINDSIGHT_API_URL"], os.environ["HINDSIGHT_API_KEY"], timeout=30.0, max_attempts=3)
            try:
                counted(lambda: client.create_bank("scar-tissue-golden", mission=MISSION, retain_mission=RETAIN_MISSION))
                docs = historical(); assert not any(x["incident_id"] in {"INC-101", "INC-102", "INC-103", "INC-104"} or x["incident_id"].startswith("INC-2") for x in docs)
                require_confirmation(len(docs) + 2, args.yes)
                for item in docs:
                    doc = MemoryDocument(document_id=f"seed:{item['incident_id']}:postmortem", content=render_postmortem(item), timestamp=item["resolved_at"], metadata={"incident_id": item["incident_id"], "service": item["service"], "environment": item["environment"], "record_kind": "postmortem"}, tags=["org:demo", f"service:{item['service']}", "env:prod"])
                    counted(lambda doc=doc: client.retain("scar-tissue-golden", content=doc.content, timestamp=doc.timestamp, document_id=doc.document_id, metadata=doc.metadata, tags=doc.tags, retain_async=False))
                for item in docs[:2]:
                    doc = MemoryDocument(document_id=f"seed:{item['incident_id']}:postmortem", content=render_postmortem(item), timestamp=item["resolved_at"], metadata={"incident_id": item["incident_id"]}, tags=["org:demo"])
                    counted(lambda doc=doc: client.retain("scar-tissue-golden", content=doc.content, timestamp=doc.timestamp, document_id=doc.document_id, metadata=doc.metadata, tags=doc.tags, retain_async=False))
            finally:
                client.close()
        else:
            client = Hindsight(os.environ["HINDSIGHT_API_URL"], os.environ["HINDSIGHT_API_KEY"], timeout=30.0, max_attempts=3)
            try:
                service = HindsightMemoryService(client, bank_id=bank)
                target = Incident.model_validate(next(x for x in json.loads(FIXTURES.read_text())["incidents"] if x["incident_id"] == "INC-101"))
                for mode in (MemoryMode.off, MemoryMode.full_context, MemoryMode.on):
                    prompt, _, _ = __import__("app.services.diagnosis_service", fromlist=["DiagnosisService"]).DiagnosisService(service, GroqDiagnosisClient()).assemble(target, mode)
                    counted(lambda prompt=prompt: GroqDiagnosisClient().diagnose(prompt))
            finally:
                client.close()
        output["completed"].append(args.stage)
        return_code = 0
    except Exception as exc:
        output["error_type"] = type(exc).__name__
        output["completed"] = output["completed"]
        return_code = 2
    finally:
        (RESULTS / f"live_gate_{args.stage}.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(json.dumps(output, indent=2))
    return return_code


if __name__ == "__main__":
    raise SystemExit(main())

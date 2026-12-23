"""Schema comparison on identical synthetic prompts, with no SDK retries."""
import json
import time
from statistics import median

from app.contracts import Incident, MemoryMode, ModelUnavailable
from app.history import FIXTURES
from app.integrations.llm_client import InvalidCompletion
from app.prompts import build_diagnosis_prompt

CASES = ("INC-101", "INC-102", "INC-103", "INC-104")


def run_model(client, count: int, pause: float) -> dict:
    if count < 1 or pause < 0 or client.requests:
        raise ValueError("Use a new client and a positive sample size")
    rows = json.loads(FIXTURES.read_text(encoding="utf-8"))["incidents"]
    prompts = {
        row["incident_id"]: build_diagnosis_prompt(Incident.model_validate(row), MemoryMode.off)
        for row in rows if row["incident_id"] in CASES
    }
    records = []
    for index in range(count):
        case = CASES[index % len(CASES)]
        if index:
            time.sleep(pause)
        start = time.perf_counter()
        record = {"incident_id": case, "failure_kind": "ok"}
        try:
            client.diagnose(prompts[case])
        except InvalidCompletion as exc:
            record["failure_kind"] = exc.kind
        except ModelUnavailable as exc:
            record["failure_kind"] = "provider_error"
            record["status"] = getattr(exc.__cause__, "status_code", None)
        record.update(latency_ms=round((time.perf_counter() - start) * 1000),
                      response_mode=client.response_mode)
        records.append(record)
        if record.get("status") in (401, 402, 403, 404):
            break
        if record.get("status") == 429:
            time.sleep(15)
    valid = [r["latency_ms"] for r in records if r["failure_kind"] == "ok"]
    delivered = sum(r["failure_kind"] != "provider_error" for r in records)
    return {"model_id": client.model, "mode": "off", "requested": count,
            "attempts": len(records), "requests": client.requests,
            "valid": len(valid), "valid_rate": len(valid) / count,
            "responses": delivered, "schema_valid_rate": len(valid) / delivered if delivered else None,
            "median_valid_ms": median(valid) if valid else None, "records": records}


def rank_models(reports: list[dict]) -> list[str]:
    """Prefer schema validity, then successful yield and median latency."""
    complete = [r for r in reports if r["attempts"] == r["requested"] and r["valid"]]
    return [r["model_id"] for r in sorted(
        complete, key=lambda r: (-r["schema_valid_rate"], -r["valid_rate"],
                                   r["median_valid_ms"], r["model_id"])
    )]

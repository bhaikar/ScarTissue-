"""Explicit Part A model bridge for approved verification callers only."""
import json
import os
from pathlib import Path
import subprocess
import time

from app.contracts import (
    CitationValidationFailed, DiagnosisResult, Incident, MemoryMode, MemoryService,
    MemoryUnavailable, ModelOutputInvalid, ModelUnavailable,
)
from app.services.hindsight_evidence import linked_facts
from app.services.offline_hindsight import PART_A, PYTHON, recall_input

WORKER = Path(__file__).with_name("diagnosis_worker.py")
MODEL = "openai/gpt-oss-120b"


def current_observations(incident: Incident) -> dict:
    data = recall_input(incident)
    # Part A filters metrics by name. Preserve Part B's readings and units
    # without importing resolution fields or arbitrary fixture extras.
    data["symptoms"].extend(
        f"{m.name}: {m.during} {m.unit or ''}".strip()
        for m in incident.metrics if m.during is not None
    )
    data["logs"] = "\n".join(f"{x.timestamp} {x.level} {x.message}" for x in incident.logs)
    return data


class GroqDiagnosisService:
    def __init__(self, memory: MemoryService, *, approved_model: str):
        if approved_model != MODEL:
            raise ValueError("Verification requires the pinned model")
        self.memory = memory
        self.model = approved_model

    def diagnose(self, incident: Incident, mode: MemoryMode) -> DiagnosisResult:
        start = time.monotonic()
        key = os.environ.get("LLM_API_KEY", "")
        if not key.strip() or os.environ.get("SCARTISSUE_APPROVED_MODEL") != self.model:
            raise ModelUnavailable("Model verification disabled")
        facts = []
        if mode is MemoryMode.on:
            facts = linked_facts(self.memory.recall(incident), exclude_incident=incident.incident_id)
        request = dict(incident=current_observations(incident), mode=mode.value,
                       facts=[f.model_dump(mode="json") for f in facts])
        env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR", "TEMP", "TMP", "SCARTISSUE_GROQ_JOURNAL") if k in os.environ}
        env.update(LLM_API_KEY=key, SCARTISSUE_APPROVED_MODEL=self.model)
        try:
            proc = subprocess.run(
                [str(PYTHON), "-I", "-B", str(WORKER)], cwd=PART_A, env=env,
                input=json.dumps(request), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                check=True, timeout=70, encoding="utf-8",
            )
        except (OSError, subprocess.SubprocessError, UnicodeError):
            raise ModelUnavailable("Diagnosis worker unavailable") from None
        try:
            response = json.loads(proc.stdout)
            if not isinstance(response, dict):
                raise ValueError()
            if response.get("error") == "memory":
                raise MemoryUnavailable()
            if response.get("error") == "model":
                raise ModelUnavailable()
            result = DiagnosisResult.model_validate(response)
        except ValueError:
            raise ModelOutputInvalid() from None
        if result.model_id != self.model or result.mode != mode:
            raise ModelOutputInvalid()
        if result.validation_status != "valid" or incident.incident_id in result.source_incident_ids:
            raise CitationValidationFailed()
        if mode == MemoryMode.on and any(f not in facts for f in result.memory_evidence):
            raise CitationValidationFailed()
        result.latency_ms = round(1000 * (time.monotonic() - start))
        return result

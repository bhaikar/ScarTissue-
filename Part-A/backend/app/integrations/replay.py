"""Replay a pinned synthetic diagnosis through the ordinary evidence checks."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from pydantic import ValidationError

from app.contracts import DiagnosisResult, Incident, MemoryMode, ModelOutputInvalid, ModelUnavailable
from app.integrations.llm_client import DiagnosisResponse, parse_diagnosis_output
from app.services.diagnosis_service import DiagnosisService

RECORDING = Path(__file__).resolve().parents[3] / "eval/results/live_gate_diagnose.json"


class ReplayService:
    def __init__(self, path: Path = RECORDING, *, model: str = "openai/gpt-oss-120b"):
        self.model = model
        try:
            recording = json.loads(path.read_text(encoding="utf-8"))
            if recording["completed"] != ["diagnose"]:
                raise ModelOutputInvalid("Incomplete recording")
            self.incident_id = recording["incident_id"]
            self.entries = {MemoryMode(row["result"]["mode"]): row for row in recording["records"]}
            if set(self.entries) != set(MemoryMode) or len(recording["records"]) != len(self.entries):
                raise ModelOutputInvalid("Missing or duplicate mode in recording")
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise ModelOutputInvalid("Cannot load replay recording") from exc

    def diagnose(self, incident: Incident, mode: MemoryMode) -> DiagnosisResult:
        if incident.incident_id != self.incident_id:
            raise ModelUnavailable("No replay for this incident")
        entry = self.entries[mode]
        try:
            saved = DiagnosisResult.model_validate(entry["result"])
            output = parse_diagnosis_output(json.dumps({
                **entry["result"]["output"], "confidence": entry["original_confidence"],
            }))
            expected_hash = entry["prompt_sha256"]
            response_mode = entry["response_mode"]
        except (ValidationError, TypeError, KeyError) as exc:
            raise ModelOutputInvalid("Invalid replay entry") from exc
        if saved.model_id != self.model:
            raise ModelUnavailable("No replay for this model")

        class Playback:
            def recall(self, observed):
                return saved.memory_evidence

            def diagnose(self, prompt):
                if hashlib.sha256(prompt.encode()).hexdigest() != expected_hash:
                    raise ModelUnavailable("No replay for this prompt and evidence")
                return DiagnosisResponse(output, saved.model_id, 0, response_mode)

        playback = Playback()
        checked = DiagnosisService(playback, playback).diagnose(incident, mode)
        # Preserve the original capture latency for stable, clearly labeled replay.
        checked = checked.model_copy(update={"latency_ms": saved.latency_ms})
        if checked.validation_status != "valid" or checked != saved:
            raise ModelOutputInvalid("Replay failed citation, evidence or confidence checks")
        return checked

"""Part A process. Only the model client gets network credentials."""
import json
import os
from pathlib import Path
import sys


class Snapshot:
    def __init__(self, facts):
        self.facts = facts

    def recall(self, incident):
        return self.facts


def main():
    request = json.load(sys.stdin)
    model = os.environ["SCARTISSUE_APPROVED_MODEL"]
    if model != "openai/gpt-oss-120b":
        raise ValueError("Unexpected model")
    sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "Part-A/backend"))
    from app.contracts import (
        Incident, MemoryEvidence, MemoryMode, MemoryUnavailable, ModelOutputInvalid, ModelUnavailable,
    )
    from app.integrations.llm_client import GroqDiagnosisClient
    from app.services.diagnosis_service import DiagnosisService

    incident = Incident.model_validate(request["incident"])
    mode = MemoryMode(request["mode"])
    memory = Snapshot([MemoryEvidence.model_validate(row) for row in request["facts"]])
    try:
        client = GroqDiagnosisClient(model=model, max_retries=0)
        try:
            result = DiagnosisService(memory, client).diagnose(incident, mode)
            print(result.model_dump_json())
        finally:
            client.client.close()
    except MemoryUnavailable:
        print(json.dumps({"error": "memory"}))
    except ModelOutputInvalid:
        print(json.dumps({"error": "invalid"}))
    except ModelUnavailable:
        print(json.dumps({"error": "model"}))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        sys.exit(1)

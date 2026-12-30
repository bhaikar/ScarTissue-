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

    class CountedClient(GroqDiagnosisClient):
        def _request(self, prompt):
            path = os.environ.get("SCARTISSUE_GROQ_JOURNAL")
            if not path:
                return super()._request(prompt)
            # The verifier runs one worker at a time. Charge uncertain attempts too.
            with open(path, "r+", encoding="utf-8") as stream:
                attempts = sum(json.loads(line)["event"] == "started" for line in stream)
                if attempts >= 6 or self.requests >= 2:
                    raise ModelUnavailable("Request limit reached")

                def record(event, status=None):
                    entry = dict(event=event, mode=mode.value, attempt=attempts + 1,
                                 format=self.response_mode, status=status)
                    print(json.dumps(entry), file=stream, flush=True)
                    os.fsync(stream.fileno())

                record("started")
                try:
                    response = super()._request(prompt)
                except Exception as exc:
                    record("failed", getattr(exc, "status_code", None))
                    raise
                record("returned")
                return response

    incident = Incident.model_validate(request["incident"])
    mode = MemoryMode(request["mode"])
    memory = Snapshot([MemoryEvidence.model_validate(row) for row in request["facts"]])
    try:
        client = CountedClient(model=model, max_retries=0)
        try:
            result = DiagnosisService(memory, client).diagnose(incident, mode)
            # Windows pipes may use a legacy code page even when the parent reads UTF-8.
            print(json.dumps(result.model_dump(mode="json"), ensure_ascii=True))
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

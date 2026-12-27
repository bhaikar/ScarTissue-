"""Single-operation Part A worker for a temporary verification bank only."""
import asyncio
import json
import os
from pathlib import Path
import re
import sys


class SingleOperation:
    """Limit each worker to one SDK operation, including list pagination."""

    def __init__(self, client):
        self.client = client
        self.used = False

    def __getattr__(self, name):
        if name not in {"recall", "retain", "list_memories"} or self.used:
            raise RuntimeError("Verification operation limit reached")
        self.used = True
        return getattr(self.client, name)


def main():
    request = json.load(sys.stdin)
    bank = request["bank"]
    if (not re.fullmatch(r"scartissue-verify-[a-f0-9]{32}", bank)
            or bank != os.environ.get("SCARTISSUE_APPROVED_BANK")
            or request["operation"] not in {"recall", "retain", "list"}):
        raise ValueError("Unapproved operation")

    sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "Part-A/backend"))
    from hindsight_client import Hindsight
    from app.contracts import Incident, MemoryDocument
    from app.integrations.hindsight_memory import HindsightMemoryService

    client = Hindsight(os.environ["HINDSIGHT_API_URL"], os.environ["HINDSIGHT_API_KEY"],
                       timeout=18.0, max_attempts=1)
    try:
        memory = HindsightMemoryService(SingleOperation(client), bank_id=bank)
        match request["operation"]:
            case "retain":
                result = memory.retain(MemoryDocument.model_validate(request["document"]))
            case "recall":
                result = memory.recall(Incident.model_validate(request["incident"]))
            case "list":
                result = memory.list_memories(request.get("incident_id"))
        if isinstance(result, list):
            result = [fact.model_dump(mode="json") for fact in result]
        print(json.dumps(result))
    finally:
        client.close()


if __name__ == "__main__":
    try:
        with asyncio.Runner():
            main()
    except Exception:
        # Never pass provider response bodies, credentials or tracebacks to the API.
        sys.exit(1)

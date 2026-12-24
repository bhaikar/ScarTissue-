"""Run only as an isolated Part A process. There is no live transport here."""
import asyncio
import json
from pathlib import Path
import sys


def deny_network(event, args):
    if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto"}:
        raise PermissionError("Offline worker cannot use the network")


class LocalMemoryAPI:
    """Replace the pinned SDK's HTTP boundary with synthetic, SQLite-backed data."""

    def __init__(self, request):
        self.request = request
        self.rows = [
            {**row, "id": row["fact_id"], "metadata": {"incident_id": row["incident_id"]}}
            for row in request.get("facts", [])
        ]

    async def recall_memories(self, bank_id, recall_request, **kwargs):
        incident = self.request["incident"]
        prefix = f"service={incident['service']} | environment={incident['environment']}"
        if (not recall_request.query.startswith(prefix) or len(recall_request.query) > 1200
                or recall_request.tags != ["org:demo"] or recall_request.tags_match != "all_strict"):
            raise ValueError("Invalid query or scope")
        return {"results": self.rows}

    async def list_memories(self, bank_id, *, limit, offset, **kwargs):
        return {"items": self.rows[offset:offset + limit], "total": len(self.rows)}

    async def retain_memories(self, bank_id, retain_request, **kwargs):
        doc = self.request["document"]
        item, = retain_request.items
        if (retain_request.var_async is not False or item.document_id != doc["document_id"]
                or item.content.actual_instance != doc["content"] or item.metadata != doc["metadata"]
                or item.tags != doc["tags"] or "org:demo" not in item.tags
                or item.timestamp.actual_instance != doc["timestamp"]):
            raise ValueError("Incomplete retention request")
        return {"success": True, "bank_id": bank_id, "async": False}


def main():
    sys.addaudithook(deny_network)
    # Both packages are named app. Import only the sibling checkout in this process.
    sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "Part-A/backend"))
    from hindsight_client import Hindsight
    from app.contracts import Incident, MemoryDocument
    from app.integrations.hindsight_memory import HindsightMemoryService

    request = json.load(sys.stdin)
    client = Hindsight(base_url="offline://scartissue", max_attempts=1)
    try:
        client._memory_api = LocalMemoryAPI(request)
        memory = HindsightMemoryService(client, bank_id="offline-demo")
        match request["operation"]:
            case "retain":
                result = memory.retain(MemoryDocument.model_validate(request["document"]))
            case "recall":
                result = memory.recall(Incident.model_validate(request["incident"]))
            case "list":
                result = memory.list_memories(request.get("incident_id"))
            case _:
                raise ValueError("Unsupported memory operation")
        if isinstance(result, list):
            result = [fact.model_dump(mode="json") for fact in result]
        print(json.dumps(result))
    finally:
        client.close()


if __name__ == "__main__":
    # Windows initializes a private socket pair when the event loop starts.
    # Set it up before blocking all subsequent network calls and importing the SDK.
    with asyncio.Runner():
        main()

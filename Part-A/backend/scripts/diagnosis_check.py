"""Capture the exact synthetic inputs and validated outputs for each mode."""
import asyncio
import hashlib
import json
import time
import uuid

from app.contracts import Incident, MemoryMode, MemoryUnavailable
from app.history import FIXTURES, seed_documents
from app.integrations.hindsight_memory import HindsightMemoryService
from app.services.diagnosis_service import DiagnosisService


def target_incident():
    rows = json.loads(FIXTURES.read_text(encoding="utf-8"))["incidents"]
    return Incident.model_validate(next(x for x in rows if x["incident_id"] == "INC-101"))


class RecordingClient:
    def __init__(self, model):
        self.model = model

    def diagnose(self, prompt):
        self.prompt_sha256 = hashlib.sha256(prompt.encode()).hexdigest()
        self.response = self.model.diagnose(prompt)
        return self.response


def compare_modes(memory, model, output, pause):
    target = target_incident()
    recorder = RecordingClient(model)
    service = DiagnosisService(memory, recorder)
    output.update(incident_id=target.incident_id, records=[])
    for mode in (MemoryMode.off, MemoryMode.on, MemoryMode.full_context):
        if output["records"]:
            time.sleep(pause)
        result = service.diagnose(target, mode)
        output["records"].append({
            "prompt_sha256": recorder.prompt_sha256,
            "response_mode": recorder.response.response_mode,
            "original_confidence": recorder.response.output.confidence,
            "result": result.model_dump(mode="json"),
        })
    if any(r["result"]["validation_status"] != "valid" for r in output["records"]):
        raise ValueError("Unverified incident citation")
    if not output["records"][1]["result"]["recalled_fact_ids"]:
        raise MemoryUnavailable("INC-101 recalled no evidence")


def check_diagnosis(client, model, output, counted, *, bank, temporary, pause,
                    mission, retain_mission):
    if temporary:
        bank = f"scar-tissue-phase2-{uuid.uuid4().hex}"
        counted(lambda: client.create_bank(bank, mission=mission, retain_mission=retain_mission))
    try:
        if temporary:
            items = [doc.model_dump(mode="json") for doc in seed_documents()]
            for _ in range(2):
                response = counted(lambda: client.retain_batch(bank, items=items, retain_async=False))
                if (not response.success or response.bank_id != bank or response.var_async
                        or response.items_count != len(items)):
                    raise MemoryUnavailable("Batch retention was not confirmed")
            page = counted(lambda: asyncio.get_event_loop().run_until_complete(
                client.documents.list_documents(bank, limit=len(items) + 1)
            ))
            if page.total != len(items) or {d.id for d in page.items} != {i["document_id"] for i in items}:
                raise MemoryUnavailable("Repeated seed did not preserve document IDs")
            output["seed"] = {"passes": 2, "unique_documents": page.total}

        memory = HindsightMemoryService(client, bank_id=bank)

        class CountedMemory:
            def recall(self, incident):
                return counted(lambda: memory.recall(incident))

        compare_modes(CountedMemory(), model, output, pause)
    finally:
        if temporary:
            counted(lambda: client.delete_bank(bank))
            output["temporary_bank_deleted"] = True

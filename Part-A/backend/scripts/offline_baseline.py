"""Transparent local test doubles. No provider, case-ID dispatch or answer keys."""
import json
import re

from app.contracts import DiagnosisOutput, MemoryEvidence
from app.integrations.llm_client import DiagnosisResponse, parse_diagnosis_output
from app.services.memory_service import build_recall_query


def terms(text):
    return set(re.findall(r"[a-z]{4,}", text.casefold())) - {"prod", "service", "environment"}


class LocalIndex:
    """Rank whole documents by shared words with the actual Part A recall query."""

    def __init__(self):
        self.documents = {}

    def retain(self, doc):
        self.documents[doc.document_id] = doc
        return doc.document_id

    def reset(self):
        self.documents.clear()

    def recall(self, incident):
        query = terms(build_recall_query(incident))
        candidates = []
        for doc in self.documents.values():
            source = doc.metadata["incident_id"]
            if source == incident.incident_id:
                continue
            overlap = len(query & terms(doc.content))
            if overlap:
                candidates.append((-overlap, doc.document_id, source, doc.content))
        return [MemoryEvidence(fact_id="offline:" + key, document_id=key, incident_id=source,
                               text=content, type="experience")
                for _, key, source, content in sorted(candidates)]


def block(prompt, name):
    marker = '<DATA name="' + name
    return json.loads(prompt.split(marker, 1)[1].split("\n", 2)[1])


class SignalBaseline:
    """An intentionally small heuristic operating only on the assembled prompt."""

    def diagnose(self, prompt):
        current = block(prompt, "CURRENT_EVIDENCE")
        history = block(prompt, "HISTORY_")
        metrics = current["metrics"]
        change = terms(current["deployment"].get("change", ""))
        corrections = [row for row in history if "Corrected fact:" in row["text"]
                       and len(change & terms(row["text"])) >= 2]
        use_correction = False
        if metrics.get("tls_errors", 0) > 0:
            cause, check = "certificate expiry", "Verify TLS certificate expiry"
        elif metrics.get("lock_wait_seconds", 0) > 0:
            cause, check = "lock contention", "Inspect blocked database sessions"
        elif corrections:
            use_correction = True
            cause = corrections[0]["text"].split("Corrected fact: ", 1)[1].splitlines()[0]
            check = "Verify the correction against this deployment"
        elif metrics.get("retry_attempts", 0) > 5:
            cause, check = "retry amplification", "Check retry volume against dependency load"
        else:
            cause, check = "undetermined", "Collect traces and deployment timing"

        matches = corrections[:1] if use_correction else [
            row for row in history if "Confirmed root cause: " + cause in row["text"]
        ]
        avoided = []
        for row in matches:
            for line in row["text"].splitlines():
                if line.startswith("FAILED: "):
                    avoided.append({"approach": line[8:].split(" — ")[0],
                                    "reason": row["incident_id"] + " " + line})
        output = DiagnosisOutput(
            summary=cause, confidence="medium" if matches else "low",
            hypotheses=[{"cause": cause, "current_evidence": current["symptoms"],
                         "supporting_incident_ids": sorted({row["incident_id"] for row in matches})}],
            recommended_actions=[{"action": check, "reason": "Confirm the current cause before acting"}],
            approaches_to_avoid=avoided,
            missing_evidence=["Dependency traces", "Deployment timing"] if cause == "undetermined" else [],
        )
        parsed = parse_diagnosis_output(output.model_dump_json())
        return DiagnosisResponse(parsed, "offline/signal-baseline-v1", 0, "local")

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


def _lines(values: list[str]) -> str:
    return "\n".join(f"- {value}" for value in values)


def render_postmortem(incident: Mapping[str, Any]) -> str:
    attempts = incident.get("attempts", [])
    failed = [f"FAILED: {a['action']} — {a['outcome']}; verification: {a['verification']}" for a in attempts if str(a.get("outcome", "")).upper() == "FAILED"]
    succeeded = [f"SUCCEEDED: {a['action']} — {a['outcome']}; verification: {a['verification']}" for a in attempts if str(a.get("outcome", "")).upper() == "SUCCEEDED"]
    return "\n".join([
        f"Incident: {incident['incident_id']}",
        f"Service: {incident['service']}",
        f"Symptoms: {_lines(incident['symptoms'])}",
        f"Confirmed root cause: {incident.get('confirmed_root_cause')}",
        "Failed remediation:", *failed,
        "Verified remediation:", *succeeded,
        "Applicability conditions:", _lines(incident["applicability_conditions"]),
        "Contradiction conditions:", _lines(incident["contradiction_conditions"]),
        f"Preventive action: {incident['preventive_action']}",
    ])


def render_correction(correction: Mapping[str, Any]) -> str:
    return "\n".join([
        f"Correction: {correction['correction_id']}",
        f"Incident: {correction['incident_id']}",
        f"Wrong hypothesis: {correction['wrong_hypothesis']}",
        f"Corrected fact: {correction['corrected_fact']}",
        f"FAILED: Earlier guidance was wrong — verification: {correction['supporting_evidence']}",
        f"SUCCEEDED: Engineer correction — verification: {correction['engineer_confidence']}",
        f"Applicability conditions: {', '.join(correction['applicability_conditions'])}",
        f"Contradiction conditions: {', '.join(correction['contradiction_conditions'])}",
    ])


def render_resolution(resolution: Mapping[str, Any]) -> str:
    outcome = str(resolution["outcome"]).upper()
    return "\n".join([
        f"Resolution: {resolution['resolution_id']}",
        f"Incident: {resolution['incident_id']}",
        f"{outcome}: {resolution['action']} — verification: {resolution['verification_evidence']}",
        f"Confirmed root cause: {resolution['confirmed_root_cause']}",
        f"Applicability conditions: {', '.join(resolution['applicability_conditions'])}",
        f"Contradiction conditions: {', '.join(resolution['contradiction_conditions'])}",
    ])

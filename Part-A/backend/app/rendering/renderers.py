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


def _text(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Learning text must be nonempty")
    return " ".join(value.split())


def _items(values, *, required=False) -> str:
    if isinstance(values, str):
        values = [values]
    if not isinstance(values, list) or (required and not values):
        raise ValueError("Expected a list of evidence or conditions")
    return " | ".join(_text(value) for value in values) or "unspecified"


def _conditions(record: Mapping[str, Any]) -> list[str]:
    return [
        f"Applicability conditions: {_items(record.get('applicability_conditions', []))}",
        f"Contradiction conditions: {_items(record.get('contradiction_conditions', []))}",
    ]


def render_correction(correction: Mapping[str, Any]) -> str:
    confidence = correction["engineer_confidence"]
    supersedes = correction.get("supersedes", False)
    if confidence not in ("low", "medium", "high") or type(supersedes) is not bool:
        raise ValueError("Invalid correction confidence or scope")
    return "\n".join([
        f"Correction: {correction['correction_id']}",
        f"Incident: {correction['incident_id']}",
        f"Wrong hypothesis: {_text(correction['wrong_hypothesis'])}",
        f"Corrected fact: {_text(correction['corrected_fact'])}",
        f"Supporting evidence: {_items(correction['supporting_evidence'], required=True)}",
        f"Engineer confidence: {confidence}",
        "Effect: supersedes earlier guidance" if supersedes else "Effect: narrows earlier guidance",
        *_conditions(correction),
    ])


def render_resolution(resolution: Mapping[str, Any]) -> str:
    outcome = _text(resolution["outcome"]).upper()
    if outcome not in {"SUCCEEDED", "FAILED", "PARTIAL"}:
        raise ValueError("Unsupported resolution outcome")
    return "\n".join([
        f"Resolution: {resolution['resolution_id']}",
        f"Incident: {resolution['incident_id']}",
        f"{outcome}: {_text(resolution['action'])}",
        f"Verification: {_items(resolution['verification_evidence'], required=True)}",
        f"Confirmed root cause: {_text(resolution['confirmed_root_cause'])}",
        *_conditions(resolution),
    ])

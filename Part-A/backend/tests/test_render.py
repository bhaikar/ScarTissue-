from app.rendering import render_correction, render_postmortem, render_resolution


def test_postmortem_keeps_failed_and_succeeded_actions():
    text = render_postmortem({
        "incident_id": "INC-017", "service": "checkout", "symptoms": ["retries"], "confirmed_root_cause": "retry amplification",
        "attempts": [{"action": "Increase DB pool", "outcome": "FAILED", "verification": "CPU worsened"}, {"action": "Rollback", "outcome": "SUCCEEDED", "verification": "CPU recovered"}],
        "applicability_conditions": ["high retries"], "contradiction_conditions": ["valid TLS"], "preventive_action": "cap retries",
    })
    assert "FAILED: Increase DB pool" in text
    assert "SUCCEEDED: Rollback" in text
    assert "Applicability conditions" in text and "Contradiction conditions" in text


def test_correction_and_resolution_are_deterministic():
    correction = {"correction_id": "c1", "incident_id": "INC-103", "wrong_hypothesis": "retries", "corrected_fact": "locks", "supporting_evidence": "lock waits", "engineer_confidence": "high", "applicability_conditions": ["locks"], "contradiction_conditions": ["no locks"]}
    resolution = {"resolution_id": "r1", "incident_id": "INC-017", "outcome": "succeeded", "action": "rollback", "verification_evidence": "recovered", "confirmed_root_cause": "retries", "applicability_conditions": ["high retries"], "contradiction_conditions": ["normal retries"]}
    assert render_correction(correction) == render_correction(correction)
    assert render_resolution(resolution).startswith("Resolution: r1\n")

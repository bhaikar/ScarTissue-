"""Pure memory query helpers for Part A.

The query builder deliberately avoids raw logs and uses a conservative 1,200-character
budget, assuming Hindsight's 500-token query limit and an average English token length
of roughly 2.4 characters plus separators.
"""
from __future__ import annotations

from typing import Any

from app.contracts import Incident

QUERY_CHAR_BUDGET = 1200


def _text(value: Any) -> str:
    return " ".join(str(value).split())


def build_recall_query(incident: Incident) -> str:
    deployment = incident.deployment or {}
    metrics = incident.metrics or {}
    parts = [
        f"service={incident.service}",
        f"environment={incident.environment}",
    ]
    if incident.symptoms:
        parts.append("symptoms=" + "; ".join(_text(item) for item in incident.symptoms[:4]))
    change = deployment.get("change")
    if change:
        parts.append("deployment_change=" + _text(change))
    for key in ("retry_attempts_before", "retry_attempts_after", "retry_attempts", "error_rate", "lock_wait_seconds", "tls_errors", "db_cpu_after"):
        if key in metrics:
            parts.append(f"{key}={_text(metrics[key])}")
    signatures = [item for item in incident.diagnostic_evidence[:4] if item]
    if signatures:
        parts.append("signatures=" + "; ".join(_text(item) for item in signatures))
    query = " | ".join(parts)
    if len(query) <= QUERY_CHAR_BUDGET:
        return query
    return query[: QUERY_CHAR_BUDGET - 1].rstrip() + "…"

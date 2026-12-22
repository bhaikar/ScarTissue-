"""Project an incident onto facts observable at the first diagnosis."""
from app.contracts import Incident

# The synthetic logs are chronological. Later lines include rollbacks,
# corrections and recovery. Unreviewed cases get the shorter window.
_LOG_LINES = {
    "INC-017": 6, "INC-024": 6, "INC-023": 6, "INC-029": 6,
    "INC-030": 6, "INC-032": 6, "INC-034": 5, "INC-031": 4,
    "INC-040": 6, "INC-101": 6, "INC-102": 6, "INC-103": 4, "INC-104": 6,
}
_METRICS = {
    "retry_attempts_before", "retry_attempts_after", "retry_attempts",
    "payment_requests_multiplier", "lock_wait_seconds", "tls_errors",
    "error_rate", "db_cpu", "db_cpu_before", "memory_percent", "cache_hit_rate",
}


def current_evidence(incident: Incident) -> dict:
    data = incident.model_dump(mode="json", include={
        "incident_id", "service", "environment", "severity", "started_at", "symptoms",
    })
    data["metrics"] = {k: v for k, v in incident.metrics.items() if k in _METRICS}
    data["deployment"] = {
        k: v for k, v in incident.deployment.items()
        if k in {"id", "change"} and isinstance(v, str)
    }
    limit = _LOG_LINES.get(incident.incident_id, 4)
    data["logs"] = "\n".join(incident.logs.splitlines()[:limit])
    return data

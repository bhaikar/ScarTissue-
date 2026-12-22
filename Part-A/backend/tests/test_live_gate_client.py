from scripts import live_gate


def test_bake_off_client_is_constructed_without_sdk_retries(monkeypatch):
    seen = {}

    def constructor(**kwargs):
        seen.update(kwargs)
        return object()

    monkeypatch.setattr(live_gate, "GroqDiagnosisClient", constructor)
    assert live_gate.construct_bakeoff_client() is not None
    assert seen == {"max_retries": 0}

from scripts.check_keys import format_result


def test_format_result_never_includes_key_material():
    key = "gsk_test_secret_value"
    exc = RuntimeError(key)
    exc.status_code = 401
    output = format_result("Groq", False, exc)
    assert key not in output
    assert "headers" not in output.lower()
    assert "status_code=401" in output
    assert "exception_class=RuntimeError" in output


def test_success_format_contains_status_and_response_type():
    response = type("BankListResponse", (), {})()
    assert format_result("Hindsight", True, response=response) == "Hindsight: succeeded=True response_type=BankListResponse"

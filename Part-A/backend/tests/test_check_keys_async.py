import asyncio
import warnings


def resolve_response(call):
    result = call()
    if asyncio.iscoroutine(result):
        return asyncio.run(result)
    return result


def test_real_coroutine_is_awaited_before_success():
    async def real_coroutine():
        return object()

    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        response = resolve_response(real_coroutine)
    assert response is not None


def test_missing_response_cannot_be_reported_as_success():
    from scripts.check_keys import format_result

    assert "succeeded=False" in format_result("Hindsight", True, response=None)

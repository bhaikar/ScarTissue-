"""Read-only provider connectivity check.

This script loads credentials only at runtime and never prints values, headers, or
provider messages. Provider call costs are UNVERIFIED.
"""
from __future__ import annotations

import asyncio
import inspect
import os
from pathlib import Path
from typing import Any, Callable

from dotenv import load_dotenv
from groq import Groq
from hindsight_client import Hindsight
from hindsight_client_api.api.banks_api import BanksApi

ENV_PATH = Path(__file__).resolve().parents[1] / ".env"

# Verified locally with inspect.signature:
GROQ_MODELS_LIST_SIGNATURE = inspect.signature(Groq.models.fget) if hasattr(Groq.models, "fget") else "Groq(api).models.list verified separately"
GROQ_LIST_SIGNATURE = inspect.signature(Groq(api_key="inspection-only").models.list)
HINDSIGHT_LIST_SIGNATURE = inspect.signature(BanksApi.list_banks)
HINDSIGHT_LIST_IS_ASYNC = inspect.iscoroutinefunction(BanksApi.list_banks)


def format_result(provider: str, succeeded: bool, exc: Exception | None = None, response: Any = None) -> str:
    if succeeded and response is not None:
        count = getattr(response, "items", None)
        count_text = f" count={len(count)}" if isinstance(count, list) else ""
        return f"{provider}: succeeded=True response_type={type(response).__name__}{count_text}"
    if succeeded:
        return f"{provider}: succeeded=False status_code=None exception_class=MissingResponse"
    status = getattr(exc, "status_code", None) or getattr(getattr(exc, "response", None), "status_code", None)
    exception_name = type(exc).__name__ if exc else "UnknownError"
    return f"{provider}: succeeded=False status_code={status} exception_class={exception_name}"


def main() -> int:
    load_dotenv(ENV_PATH, override=False)
    groq_key = os.environ.get("LLM_API_KEY")
    hindsight_url = os.environ.get("HINDSIGHT_API_URL")
    hindsight_key = os.environ.get("HINDSIGHT_API_KEY")
    print("calls: Groq models.list; Hindsight banks.list_banks")
    print("credit_cost: Groq=UNVERIFIED Hindsight=UNVERIFIED")
    if not groq_key:
        print("Groq: succeeded=False status_code=None exception_class=MissingConfiguration")
    else:
        try:
            response = Groq(api_key=groq_key, timeout=30.0, max_retries=0).models.list()
            print(format_result("Groq", True, response=response))
        except Exception as exc:
            print(format_result("Groq", False, exc))
    if not hindsight_url or not hindsight_key:
        print("Hindsight: succeeded=False status_code=None exception_class=MissingConfiguration")
    else:
        client = Hindsight(hindsight_url, hindsight_key, timeout=30.0, max_attempts=1)
        try:
            result = client.banks.list_banks(limit=1)
            response = asyncio.run(result) if inspect.iscoroutine(result) else result
            print(format_result("Hindsight", True, response=response))
        except Exception as exc:
            print(format_result("Hindsight", False, exc))
        finally:
            client.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

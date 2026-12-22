from __future__ import annotations

import os
import socket
import sys
from pathlib import Path

import pytest
import warnings

def pytest_warning_recorded(warning_message, when, nodeid, location):
    """Fail only for never-awaited warnings originating in project code."""
    if warning_message.category is RuntimeWarning and "was never awaited" in str(warning_message.message):
        filename = str(getattr(warning_message, "filename", ""))
        if "backend" in filename and "site-packages" not in filename:
            raise AssertionError(f"project coroutine was never awaited: {filename}")

BACKEND = Path(__file__).resolve().parents[1]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))


@pytest.fixture(scope="session", autouse=True)
def offline_environment():
    forbidden = [name for name in ("HINDSIGHT_API_KEY", "LLM_API_KEY") if os.environ.get(name)]
    if forbidden:
        pytest.fail("offline test session refuses credential environment variables: " + ", ".join(forbidden))
    previous = os.environ.get("DEMO_MODE")
    os.environ["DEMO_MODE"] = "replay"
    yield
    if previous is None:
        os.environ.pop("DEMO_MODE", None)
    else:
        os.environ["DEMO_MODE"] = previous


@pytest.fixture(autouse=True)
def block_network(monkeypatch):
    def address_host(address):
        if isinstance(address, tuple) and address:
            return address[0]
        return None

    original_connect = socket.socket.connect
    original_connect_ex = socket.socket.connect_ex
    original_create_connection = socket.create_connection

    def allowed_loopback(address):
        return address_host(address) in {"127.0.0.1", "::1"}

    def guarded_connect(self, address):
        if allowed_loopback(address):
            return original_connect(self, address)
        raise RuntimeError("network access is disabled for offline tests")

    def guarded_connect_ex(self, address):
        if allowed_loopback(address):
            return original_connect_ex(self, address)
        raise RuntimeError("network access is disabled for offline tests")

    def guarded_create_connection(address, *args, **kwargs):
        if allowed_loopback(address):
            return original_create_connection(address, *args, **kwargs)
        raise RuntimeError("network access is disabled for offline tests")

    monkeypatch.setattr(socket.socket, "connect", guarded_connect)
    monkeypatch.setattr(socket.socket, "connect_ex", guarded_connect_ex)
    monkeypatch.setattr(socket, "create_connection", guarded_create_connection)

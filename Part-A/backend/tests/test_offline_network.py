from __future__ import annotations

import socket

import pytest


def test_non_loopback_connect_is_blocked():
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        with pytest.raises(RuntimeError, match="network access is disabled"):
            sock.connect(("192.0.2.1", 9))
    finally:
        sock.close()


def test_loopback_socketpair_is_allowed():
    left, right = socket.socketpair()
    try:
        left.sendall(b"ok")
        assert right.recv(2) == b"ok"
    finally:
        left.close()
        right.close()

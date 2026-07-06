"""Unit tests for the Ableton client wrapper (spec §F2), Live-independent.

Every socket is faked, so these run on the build machine with no Ableton. They
pin the F2 acceptance behaviors: bounded connect, one-line actionable errors,
**no silent retry loop**, correct error taxonomy, chunked-JSON reassembly, and
that the read-only confirmation path modifies nothing.
"""

import json
import socket

import pytest

from ableton_ai.ableton_client import (
    AbletonClient,
    AbletonCommandError,
    AbletonNotRunning,
    AbletonProtocolError,
    AbletonTimeout,
    MODIFY_READ_TIMEOUT,
)

READ_ONLY_COMMANDS = {"get_session_info", "get_track_info", "get_device_parameters"}


# --- fakes -------------------------------------------------------------------

class FakeSocket:
    """A socket whose connect/recv behavior is scripted per-test."""

    def __init__(self, *, connect_exc=None, recv_scripts=None, recv_exc=None):
        self.connect_exc = connect_exc
        self.recv_scripts = list(recv_scripts or [])
        self.recv_exc = recv_exc
        self.timeouts = []
        self.sent = []
        self.connect_calls = 0
        self.recv_calls = 0
        self.closed = False

    def settimeout(self, t):
        self.timeouts.append(t)

    def connect(self, addr):
        self.connect_calls += 1
        if self.connect_exc is not None:
            raise self.connect_exc

    def sendall(self, data):
        self.sent.append(data)

    def recv(self, _n):
        self.recv_calls += 1
        if self.recv_exc is not None:
            raise self.recv_exc
        if self.recv_scripts:
            return self.recv_scripts.pop(0)
        return b""  # connection closed

    def close(self):
        self.closed = True


class ScriptedSocket:
    """Answers each command with success + responder(command)['result']."""

    def __init__(self, responder):
        self.responder = responder
        self.commands = []
        self._pending = None
        self.timeouts = []
        self.connect_calls = 0
        self.closed = False

    def settimeout(self, t):
        self.timeouts.append(t)

    def connect(self, addr):
        self.connect_calls += 1

    def sendall(self, data):
        cmd = json.loads(data.decode("utf-8"))
        self.commands.append(cmd)
        self._pending = json.dumps(
            {"status": "success", "result": self.responder(cmd)}
        ).encode("utf-8")

    def recv(self, _n):
        if self._pending is None:
            return b""
        data, self._pending = self._pending, None
        return data

    def close(self):
        self.closed = True


def client_with(fake, **kw):
    kw.setdefault("connect_timeout", 0.1)
    return AbletonClient(socket_factory=lambda: fake, **kw)


def _ok(result):
    return json.dumps({"status": "success", "result": result}).encode("utf-8")


# --- connect failures (fast, actionable, no retry) ---------------------------

@pytest.mark.parametrize("exc", [
    ConnectionRefusedError(),
    socket.timeout(),
    TimeoutError(),
    OSError("network unreachable"),
])
def test_connect_failure_raises_not_running(exc):
    fake = FakeSocket(connect_exc=exc)
    client = client_with(fake, host="1.2.3.4", port=9877)
    with pytest.raises(AbletonNotRunning) as ei:
        client.connect()
    msg = str(ei.value)
    assert "1.2.3.4:9877" in msg
    assert "docs/connection.md" in msg
    assert fake.connect_calls == 1          # no silent retry loop
    assert fake.closed is True


def test_connect_is_bounded_by_connect_timeout():
    fake = FakeSocket(connect_exc=ConnectionRefusedError())
    client = client_with(fake, connect_timeout=5.0)
    with pytest.raises(AbletonNotRunning):
        client.connect()
    assert fake.timeouts and fake.timeouts[0] == 5.0  # timeout set before connect


# --- successful round-trips --------------------------------------------------

def test_send_command_returns_result():
    fake = FakeSocket(recv_scripts=[_ok({"tempo": 126.0})])
    client = client_with(fake)
    assert client.get_session_info() == {"tempo": 126.0}
    sent = json.loads(fake.sent[0].decode("utf-8"))
    assert sent == {"type": "get_session_info", "params": {}}


def test_multichunk_json_is_reassembled():
    payload = _ok({"name": "Bass", "devices": []})
    third = len(payload) // 3 or 1
    chunks = [payload[:third], payload[third:2 * third], payload[2 * third:]]
    fake = FakeSocket(recv_scripts=chunks)
    client = client_with(fake)
    assert client.get_track_info(0) == {"name": "Bass", "devices": []}
    assert fake.recv_calls == 3


def test_lazy_connect_on_first_send():
    fake = FakeSocket(recv_scripts=[_ok({})])
    client = client_with(fake)
    assert not client.connected
    client.get_session_info()
    assert fake.connect_calls == 1
    assert client.connected


# --- error taxonomy ----------------------------------------------------------

def test_error_status_raises_command_error():
    fake = FakeSocket(recv_scripts=[
        json.dumps({"status": "error", "message": "no such track"}).encode("utf-8")
    ])
    client = client_with(fake)
    with pytest.raises(AbletonCommandError) as ei:
        client.get_track_info(99)
    assert "no such track" in str(ei.value)


def test_no_answer_raises_timeout_without_retry():
    fake = FakeSocket(recv_exc=socket.timeout())
    client = client_with(fake)
    with pytest.raises(AbletonTimeout):
        client.get_session_info()
    assert fake.recv_calls == 1          # single attempt, no spin
    assert fake.closed is True
    assert not client.connected          # socket dropped for a clean reconnect


def test_connection_closed_before_reply_raises_not_running():
    fake = FakeSocket(recv_scripts=[b""])  # server closes immediately
    client = client_with(fake)
    with pytest.raises(AbletonNotRunning) as ei:
        client.get_session_info()
    assert "before replying" in str(ei.value)


def test_non_object_reply_raises_protocol_error():
    fake = FakeSocket(recv_scripts=[b"[1, 2, 3]"])  # valid JSON, wrong shape
    client = client_with(fake)
    with pytest.raises(AbletonProtocolError):
        client.get_session_info()


def test_unparseable_reply_raises_protocol_error():
    fake = FakeSocket(recv_scripts=[b"<html>error</html>", b""])
    client = client_with(fake)
    with pytest.raises(AbletonProtocolError):
        client.get_session_info()


# --- timeout selection -------------------------------------------------------

def test_modifying_command_uses_longer_read_timeout():
    fake = FakeSocket(recv_scripts=[_ok({})])
    client = client_with(fake)
    client.send_command("set_tempo", {"tempo": 120.0})
    assert MODIFY_READ_TIMEOUT in fake.timeouts


# --- context manager ---------------------------------------------------------

def test_context_manager_connects_and_closes():
    fake = FakeSocket(recv_scripts=[_ok({})])
    with client_with(fake) as client:
        assert client.connected
    assert fake.closed is True


# --- confirm() is non-destructive (the F2 gate) ------------------------------

def _session_responder(cmd):
    t = cmd["type"]
    if t == "get_session_info":
        return {
            "tempo": 126.0,
            "signature_numerator": 4,
            "signature_denominator": 4,
            "track_count": 2,
            "is_playing": False,
        }
    if t == "get_track_info":
        idx = cmd["params"]["track_index"]
        if idx == 0:
            return {
                "name": "Bass",
                "type": "midi",
                "devices": [{"name": "Operator"}],
                "clip_slots": [{"has_clip": True}, {"has_clip": False}],
            }
        return {"name": "Drums", "type": "midi", "devices": [], "clip_slots": []}
    if t == "get_device_parameters":
        return {"parameters": [{"name": "a"}, {"name": "b"}, {"name": "c"}]}
    raise AssertionError(f"unexpected command in confirm(): {t}")


def test_confirm_reads_full_snapshot():
    fake = ScriptedSocket(_session_responder)
    client = AbletonClient(socket_factory=lambda: fake)
    report = client.confirm()
    assert report["tempo"] == 126.0
    assert report["time_signature"] == "4/4"
    assert report["track_count"] == 2
    assert report["is_playing"] is False
    assert [t["name"] for t in report["tracks"]] == ["Bass", "Drums"]
    assert report["tracks"][0]["device_count"] == 1
    assert report["tracks"][0]["clip_slots_with_clips"] == 1
    assert report["device_param_probe"]["parameter_count"] == 3


def test_confirm_issues_only_read_only_commands():
    """The F2 gate: confirmation must not modify user content."""
    fake = ScriptedSocket(_session_responder)
    client = AbletonClient(socket_factory=lambda: fake)
    client.confirm()
    issued = {c["type"] for c in fake.commands}
    assert issued <= READ_ONLY_COMMANDS, f"non-read command issued: {issued - READ_ONLY_COMMANDS}"

"""Thin, portable client for the AbletonMCP remote-script socket.

This is the connection foundation every later feature inherits (spec §F2). It
owns the three things the spec requires be solved once, in one place:

  1. a **fast, bounded connect** — a clear, actionable error within ~5s when
     Live is not reachable, with **no hang and no silent retry loop**;
  2. a single **error taxonomy** every feature can catch uniformly;
  3. the **exact wire protocol** the extended remote script speaks:
     request  ``{"type": <command>, "params": {...}}``
     response ``{"status": "success", "result": {...}}``  or
              ``{"status": "error",   "message": "..."}``.

The client performs **no writes on its own**; the read helpers here are
non-destructive (they never create, rename, or delete user content). It is
pure-stdlib and portable — it runs on whichever machine hosts Ableton Live
(macOS is the v1 target); ``host``/``port`` are configurable.

Protocol mirrored from ``ableton-mcp-extended`` @ 1116449
(``MCP_Server/server.py`` :: ``AbletonConnection``). No code copied — MIT.
"""

from __future__ import annotations

import json
import socket
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

# --- wire defaults -----------------------------------------------------------

DEFAULT_HOST = "localhost"
DEFAULT_PORT = 9877
CONNECT_TIMEOUT = 5.0        # spec §F2: actionable error within 5s if Live is down
READ_TIMEOUT = 10.0          # read-back / non-modifying commands
MODIFY_READ_TIMEOUT = 15.0   # state-modifying commands (Live needs time to apply)
RECV_BUFFER = 8192

#: Commands that change Live state -> use the longer read timeout. Mirrors the
#: extended remote script's own list; handlers ported from ableton-mcp-pro
#: (F4/F6/F8) get appended here as they land.
MODIFYING_COMMANDS = frozenset({
    "create_midi_track", "create_audio_track", "set_track_name",
    "create_clip", "add_notes_to_clip", "set_clip_name", "set_tempo",
    "fire_clip", "stop_clip", "start_playback", "stop_playback",
    "set_device_parameter", "set_device_enabled", "delete_device",
    "navigate_preset", "load_instrument_or_effect", "set_song_time",
    "set_arrangement_loop", "jump_to_cue", "create_cue_point",
    "delete_cue_point", "create_arrangement_clip",
    "create_arrangement_audio_clip", "duplicate_to_arrangement",
    "delete_arrangement_clip", "set_arrangement_clip_property",
    "set_view", "control_arrangement_view", "manage_clip_automation",
    "set_track_volume", "set_track_panning",
    # F4 ports from ableton-mcp-pro (clip editing). `get_clip_notes` /
    # `get_arrangement_clip_notes` are reads and stay on the short timeout.
    "duplicate_clip", "set_clip_loop", "undo", "redo",
    # F5 voice builder: single write is extended-native; batch is a pro port.
    "batch_set_device_parameters",
    # F6 automation: envelope trio + send level (ports from pro).
    # `get_clip_envelope` is a read and stays on the short timeout.
    "set_clip_envelope", "clear_clip_envelope", "set_send_level",
    # F7 arrangement: extended write suite + pro read-back ports.
    "create_arrangement_clip", "duplicate_to_arrangement",
    "set_arrangement_clip_property", "delete_arrangement_clip",
    "create_cue_point", "delete_cue_point", "play_arrangement",
    "set_back_to_arranger", "create_scene", "set_scene_name", "fire_scene",
    # F8 hardware: arm/record (ports from pro). record_arrangement uses an
    # explicit long timeout at the call site, not this list.
    "set_track_arm", "set_record_mode", "set_arrangement_overdub",
})

#: The remote script bounds `record_arrangement` at 300 s; the client waits a
#: touch longer so a full take isn't cut off (spec §F8).
RECORD_TIMEOUT = 310.0

_DOC = "See docs/connection.md."


# --- error taxonomy ----------------------------------------------------------

class AbletonClientError(Exception):
    """Base class for all client errors. Every message is a one-line, actionable
    diagnosis suitable for showing straight to the user."""


class AbletonNotRunning(AbletonClientError):
    """The remote script could not be reached, or dropped the connection:
    Live is closed, the AbletonMCP Control Surface is not enabled, or the
    host/port is wrong."""


class AbletonTimeout(AbletonClientError):
    """The connection was accepted but Live did not answer within the timeout."""


class AbletonCommandError(AbletonClientError):
    """Live processed the command and returned ``status: error``."""


class AbletonProtocolError(AbletonClientError):
    """The reply was not the expected JSON envelope (version/remote-script
    mismatch)."""


# --- socket factory (injectable for tests) -----------------------------------

def _default_socket_factory() -> socket.socket:
    return socket.socket(socket.AF_INET, socket.SOCK_STREAM)


def _safe_close(sock: Optional[socket.socket]) -> None:
    if sock is not None:
        try:
            sock.close()
        except OSError:
            pass


# --- client ------------------------------------------------------------------

@dataclass
class AbletonClient:
    """A single, non-reconnecting session to the AbletonMCP remote script.

    Usage::

        with AbletonClient(host="192.168.1.20") as ab:
            report = ab.confirm()          # read-only session snapshot

    One command is sent per call and exactly one response is awaited — there is
    deliberately **no retry loop**. On any failure the socket is dropped and a
    typed :class:`AbletonClientError` is raised; the caller decides whether to
    reconnect.
    """

    host: str = DEFAULT_HOST
    port: int = DEFAULT_PORT
    connect_timeout: float = CONNECT_TIMEOUT
    read_timeout: float = READ_TIMEOUT
    modify_read_timeout: float = MODIFY_READ_TIMEOUT
    socket_factory: Callable[[], socket.socket] = _default_socket_factory
    _sock: Optional[socket.socket] = field(default=None, init=False, repr=False)

    # -- lifecycle ----------------------------------------------------------

    @property
    def connected(self) -> bool:
        return self._sock is not None

    def connect(self) -> "AbletonClient":
        """Open the socket. Bounded by ``connect_timeout``; raises
        :class:`AbletonNotRunning` with an actionable message on failure.
        Idempotent — a no-op if already connected."""
        if self._sock is not None:
            return self
        sock = self.socket_factory()
        sock.settimeout(self.connect_timeout)
        try:
            sock.connect((self.host, self.port))
        except (ConnectionRefusedError, socket.timeout, TimeoutError, OSError) as exc:
            _safe_close(sock)
            raise AbletonNotRunning(
                f"Cannot reach Ableton at {self.host}:{self.port} "
                f"({type(exc).__name__}). Is Live running with the AbletonMCP "
                f"Control Surface enabled? {_DOC}"
            ) from exc
        self._sock = sock
        return self

    def close(self) -> None:
        _safe_close(self._sock)
        self._sock = None

    def __enter__(self) -> "AbletonClient":
        return self.connect()

    def __exit__(self, *exc_info: Any) -> None:
        self.close()

    # -- core round-trip ----------------------------------------------------

    def send_command(self, command_type: str, params: Optional[dict] = None,
                     *, timeout: Optional[float] = None) -> Any:
        """Send one command and return its ``result``.

        Connects lazily if needed. Exactly one request / one response, no retry.
        Raises the appropriate :class:`AbletonClientError` subclass on failure.
        ``timeout`` overrides the read timeout for long operations (e.g. the F8
        ``record_arrangement``, which the remote script bounds at 300 s).
        """
        if self._sock is None:
            self.connect()

        command = {"type": command_type, "params": params or {}}
        is_modifying = command_type in MODIFYING_COMMANDS
        wait = timeout if timeout is not None else (
            self.modify_read_timeout if is_modifying else self.read_timeout)

        try:
            self._sock.sendall(json.dumps(command).encode("utf-8"))
            self._sock.settimeout(wait)
            raw = self._receive_full_response(self._sock)
        except socket.timeout as exc:
            self.close()
            raise AbletonTimeout(
                f"Ableton did not respond to '{command_type}' within {wait}s. "
                f"If the command modifies state it may still have applied — "
                f"reconnect and read back to verify. {_DOC}"
            ) from exc
        except (ConnectionError, BrokenPipeError, ConnectionResetError, OSError) as exc:
            self.close()
            raise AbletonNotRunning(
                f"Connection to Ableton lost during '{command_type}' "
                f"({type(exc).__name__}). Is Live still running? {_DOC}"
            ) from exc

        try:
            reply = json.loads(raw.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            self.close()
            raise AbletonProtocolError(
                f"Could not parse Ableton's reply to '{command_type}' "
                f"({exc}). Remote-script/version mismatch? {_DOC}"
            ) from exc

        if not isinstance(reply, dict) or "status" not in reply:
            raise AbletonProtocolError(
                f"Malformed reply to '{command_type}': expected a JSON object "
                f"with a 'status' field. {_DOC}"
            )
        if reply.get("status") == "error":
            raise AbletonCommandError(
                f"Ableton refused '{command_type}': "
                f"{reply.get('message', 'unknown error')}"
            )
        return reply.get("result", {})

    def _receive_full_response(self, sock: socket.socket) -> bytes:
        """Read chunks until the accumulated bytes form a complete JSON object.

        A ``socket.timeout`` mid-read propagates to :meth:`send_command` (→
        :class:`AbletonTimeout`). A clean close before any data means the remote
        script never answered."""
        chunks: list[bytes] = []
        while True:
            chunk = sock.recv(RECV_BUFFER)  # may raise socket.timeout -> caller
            if not chunk:
                if not chunks:
                    raise AbletonNotRunning(
                        f"Ableton closed the connection before replying. "
                        f"Is the remote script loaded as a Control Surface? {_DOC}"
                    )
                break  # closed mid-stream; hand partial bytes to json.loads
            chunks.append(chunk)
            data = b"".join(chunks)
            try:
                json.loads(data.decode("utf-8"))
                return data
            except (json.JSONDecodeError, UnicodeDecodeError):
                continue  # incomplete JSON, keep reading
        return b"".join(chunks)

    # -- non-destructive read helpers ---------------------------------------

    def get_session_info(self) -> dict:
        """Tempo, time signature, track count, transport state (read-only)."""
        return self.send_command("get_session_info")

    def get_track_info(self, track_index: int) -> dict:
        """Name, type, clip slots, and device list for one track (read-only)."""
        return self.send_command("get_track_info", {"track_index": track_index})

    def get_device_parameters(self, track_index: int, device_index: int) -> dict:
        """Parameter list for one device on one track (read-only)."""
        return self.send_command(
            "get_device_parameters",
            {"track_index": track_index, "device_index": device_index},
        )

    # -- clip read-back (F4 ports; read-only) -------------------------------

    def get_clip_notes(self, track_index: int, clip_index: int) -> dict:
        """Notes of a Session-view MIDI clip (read-only). Reply carries
        ``notes`` (pitch/start_time/duration/velocity/mute), ``length``,
        ``clip_name``. Ported from ableton-mcp-pro; see docs/clip-editing.md."""
        return self.send_command(
            "get_clip_notes",
            {"track_index": track_index, "clip_index": clip_index},
        )

    def get_arrangement_clip_notes(self, track_index: int,
                                   arrangement_clip_index: int) -> dict:
        """Notes of an Arrangement-view MIDI clip (read-only, F4 port)."""
        return self.send_command(
            "get_arrangement_clip_notes",
            {"track_index": track_index,
             "arrangement_clip_index": arrangement_clip_index},
        )

    # -- clip edit primitives (F4 ports; state-modifying) -------------------

    def duplicate_clip(self, track_index: int, clip_index: int,
                       target_index: int = -1) -> dict:
        """Duplicate a Session clip to another slot on the same track. With
        ``target_index=-1`` the next empty slot is used. This is the
        **duplicate-first** primitive behind non-destructive edits of user
        clips (spec §2.4/§F4). Ported from pro."""
        return self.send_command(
            "duplicate_clip",
            {"track_index": track_index, "clip_index": clip_index,
             "target_index": target_index},
        )

    def set_clip_loop(self, track_index: int, clip_index: int, *,
                      loop_start: Optional[float] = None,
                      loop_end: Optional[float] = None,
                      looping: Optional[bool] = None) -> dict:
        """Set a clip's loop region / toggle (beats). Only the provided fields
        are changed; reply echoes ``looping``/``loop_start``/``loop_end``/
        ``length``. Ported from pro."""
        params: dict[str, Any] = {"track_index": track_index, "clip_index": clip_index}
        if loop_start is not None:
            params["loop_start"] = loop_start
        if loop_end is not None:
            params["loop_end"] = loop_end
        if looping is not None:
            params["looping"] = looping
        return self.send_command("set_clip_loop", params)

    def undo(self) -> dict:
        """Undo the last Live action — the safety net for edits (F4 port)."""
        return self.send_command("undo")

    def redo(self) -> dict:
        """Redo the last undone Live action (F4 port)."""
        return self.send_command("redo")

    # -- device parameters (F5 voice builder) -------------------------------

    def set_device_parameter(self, track_index: int, device_index: int, *,
                             parameter_name: Optional[str] = None,
                             parameter_index: Optional[int] = None,
                             value: float = 0.0,
                             chain_index: Optional[int] = None) -> dict:
        """Set one device parameter to a **normalized** value (0..1), by name or
        index. Reply carries ``display_value`` (used for F5 display-value
        verification), ``new_value`` (normalized), and ``clamped``. Extended
        base tool — no port needed."""
        params: dict[str, Any] = {"track_index": track_index,
                                  "device_index": device_index, "value": value}
        if parameter_name is not None:
            params["parameter_name"] = parameter_name
        if parameter_index is not None:
            params["parameter_index"] = parameter_index
        if chain_index is not None:
            params["chain_index"] = chain_index
        return self.send_command("set_device_parameter", params)

    def batch_set_device_parameters(self, track_index: int, device_index: int,
                                    parameter_indices: list[int],
                                    values: list[float]) -> dict:
        """Set several device parameters at once (normalized values), addressed
        by index. Bulk path ported from ableton-mcp-pro; the per-parameter
        :meth:`set_device_parameter` is preferred where display-value
        verification is needed. See docs/voice-builder notes."""
        return self.send_command("batch_set_device_parameters", {
            "track_index": track_index, "device_index": device_index,
            "parameter_indices": parameter_indices, "values": values,
        })

    # -- clip automation envelopes (F6 ports from pro) ----------------------

    def get_clip_envelope(self, track_index: int, clip_index: int,
                          device_index: int, parameter_index: int) -> dict:
        """Read a clip's automation envelope for one device parameter
        (read-only). Reply carries ``has_envelope`` and ``points`` (sampled
        ``{time, value}``, normalized). Ported from pro."""
        return self.send_command("get_clip_envelope", {
            "track_index": track_index, "clip_index": clip_index,
            "device_index": device_index, "parameter_index": parameter_index,
        })

    def set_clip_envelope(self, track_index: int, clip_index: int,
                          device_index: int, parameter_index: int,
                          points: list[dict]) -> dict:
        """Write automation breakpoints (``[{time, value}]``, value normalized
        0..1) for one device parameter in a clip. Does **not** clear first —
        pair with :meth:`clear_clip_envelope` for idempotent replace. Ported."""
        return self.send_command("set_clip_envelope", {
            "track_index": track_index, "clip_index": clip_index,
            "device_index": device_index, "parameter_index": parameter_index,
            "points": points,
        })

    def clear_clip_envelope(self, track_index: int, clip_index: int,
                            device_index: int, parameter_index: int) -> dict:
        """Remove a clip's automation envelope for one device parameter — the
        first half of idempotent replace (spec §F6). Ported from pro."""
        return self.send_command("clear_clip_envelope", {
            "track_index": track_index, "clip_index": clip_index,
            "device_index": device_index, "parameter_index": parameter_index,
        })

    def set_send_level(self, track_index: int, send_index: int,
                       value: float) -> dict:
        """Set a track's send level to a normalized value (0..1). Reply echoes
        ``actual_value``. Ported from pro (used for static send levels)."""
        return self.send_command("set_send_level", {
            "track_index": track_index, "send_index": send_index, "value": value,
        })

    # -- arrangement (F7: extended write suite + pro read-back ports) --------

    def get_arrangement_info(self, track_index: int = -1) -> dict:
        """Arrangement clips + transport for one track or all (``-1``).
        Read-only; extended base tool."""
        return self.send_command("get_arrangement_info", {"track_index": track_index})

    def get_cue_points(self) -> dict:
        """All cue points (read-only; extended base tool)."""
        return self.send_command("get_cue_points")

    def get_full_arrangement(self) -> dict:
        """Arrangement clips across all tracks (read-only). Ported from pro."""
        return self.send_command("get_full_arrangement")

    def get_arrangement_clips(self, track_index: int) -> dict:
        """Arrangement clips for one track (read-only). Ported from pro."""
        return self.send_command("get_arrangement_clips", {"track_index": track_index})

    def create_arrangement_clip(self, track_index: int, position: float,
                                length: float) -> dict:
        """Create an empty MIDI clip on the arrangement timeline (beats).
        NB: remote-script command string is ``create_arrangement_clip`` (the MCP
        tool name is ``create_arrangement_midi_clip`` — porter rule §2.1)."""
        return self.send_command("create_arrangement_clip", {
            "track_index": track_index, "position": position, "length": length})

    def duplicate_to_arrangement(self, track_index: int, clip_index: int,
                                 destination_time: float) -> dict:
        """Copy a Session clip onto the arrangement at ``destination_time``
        (beats). Command string ``duplicate_to_arrangement`` (tool
        ``duplicate_clip_to_arrangement``)."""
        return self.send_command("duplicate_to_arrangement", {
            "track_index": track_index, "clip_index": clip_index,
            "destination_time": destination_time})

    def set_arrangement_clip_property(self, track_index: int, clip_index: int,
                                      property: str, value: Any) -> dict:
        """Set a property (e.g. name) on an arrangement clip."""
        return self.send_command("set_arrangement_clip_property", {
            "track_index": track_index, "clip_index": clip_index,
            "property": property, "value": value})

    def create_cue_point(self, time: float, name: str = "") -> dict:
        """Create a named cue point ("locator") at ``time`` beats."""
        return self.send_command("create_cue_point", {"time": time, "name": name})

    def play_arrangement(self, time: Optional[float] = None) -> dict:
        """Start arrangement playback (optionally from ``time``). Ported from pro."""
        params = {} if time is None else {"time": time}
        return self.send_command("play_arrangement", params)

    def set_back_to_arranger(self, value: bool = True) -> dict:
        """Clear the "back to arranger" override after firing Session clips so the
        arrangement plays as written (spec §F7). Ported from pro."""
        return self.send_command("set_back_to_arranger", {"value": value})

    def create_scene(self, index: int = -1) -> dict:
        """Create a Session scene (Session-View fallback primitive, F7)."""
        return self.send_command("create_scene", {"index": index})

    def set_scene_name(self, scene_index: int, name: str) -> dict:
        """Name a Session scene (Session-View fallback, F7)."""
        return self.send_command("set_scene_name", {"scene_index": scene_index, "name": name})

    # -- hardware arm / record (F8 ports from pro) --------------------------

    def set_track_arm(self, track_index: int, arm: bool) -> dict:
        """Arm/disarm a track for recording. Reply echoes ``arm``. Ported."""
        return self.send_command("set_track_arm",
                                 {"track_index": track_index, "arm": arm})

    def set_record_mode(self, on: bool) -> dict:
        """Enable/disable global arrangement record. Ported from pro."""
        return self.send_command("set_record_mode", {"on": on})

    def set_arrangement_overdub(self, on: bool) -> dict:
        """Enable/disable arrangement overdub. Ported from pro."""
        return self.send_command("set_arrangement_overdub", {"on": on})

    def record_arrangement(self, sections: list[dict], start_time: float = 0.0) -> dict:
        """Record Session clips into the arrangement by firing scenes at timed
        intervals (``sections=[{scene_index, bars}]``). Long operation — waits up
        to :data:`RECORD_TIMEOUT`. Ported from pro."""
        return self.send_command(
            "record_arrangement",
            {"sections": sections, "start_time": start_time},
            timeout=RECORD_TIMEOUT)

    # -- high-level confirmation (read-only; used by the F2 smoke test) ------

    def confirm(self) -> dict:
        """Read a full, non-destructive snapshot of the session and return a
        structured report. Modifies nothing. This is the payload the F2 smoke
        test prints and the eventual ``/connect-check`` command surfaces.
        """
        session = self.get_session_info()
        track_count = int(
            session.get("track_count")
            or session.get("num_tracks")
            or len(session.get("tracks", []))
            or 0
        )

        tracks: list[dict] = []
        first_device: Optional[dict] = None
        for i in range(track_count):
            info = self.get_track_info(i)
            devices = info.get("devices", []) or []
            tracks.append({
                "index": i,
                "name": info.get("name"),
                "type": info.get("type") or info.get("track_type"),
                "device_count": len(devices),
                "clip_slots_with_clips": _count_clips(info),
            })
            if first_device is None and devices:
                first_device = {"track_index": i, "device_index": 0}

        device_param_probe: Optional[dict] = None
        if first_device is not None:
            params = self.get_device_parameters(**first_device)
            plist = params.get("parameters", params) if isinstance(params, dict) else params
            device_param_probe = {
                **first_device,
                "parameter_count": len(plist) if hasattr(plist, "__len__") else None,
            }

        return {
            "endpoint": f"{self.host}:{self.port}",
            "tempo": session.get("tempo"),
            "time_signature": _time_sig(session),
            "track_count": track_count,
            "is_playing": session.get("is_playing"),
            "tracks": tracks,
            "device_param_probe": device_param_probe,
        }


# --- helpers -----------------------------------------------------------------

def _count_clips(track_info: dict) -> int:
    slots = track_info.get("clip_slots") or track_info.get("clips") or []
    if not isinstance(slots, list):
        return 0
    count = 0
    for s in slots:
        if isinstance(s, dict) and (s.get("has_clip") or s.get("clip")):
            count += 1
    return count


def _time_sig(session: dict) -> Optional[str]:
    num = session.get("signature_numerator") or session.get("time_sig_numerator")
    den = session.get("signature_denominator") or session.get("time_sig_denominator")
    if num and den:
        return f"{num}/{den}"
    ts = session.get("time_signature")
    return str(ts) if ts is not None else None

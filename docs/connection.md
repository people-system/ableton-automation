# Connection setup & troubleshooting (Feature 2)

How to make Ableton Live reachable by this project and confirm the connection.

> **Two machines.** The project is **built** on a Linux box but **runs on a Mac**
> alongside Ableton Live. Everything below is done **on the Mac**, at test time.
> There is no Live on the build machine, so the live read-back is a **deferred
> checkpoint** — the unit tests (`tests/unit/`) prove the client logic without
> Live; this doc + `tests/integration/smoke_connection.py` prove the live path on
> the Mac.

## How the connection works

Ableton Live loads a **Remote Script** (`AbletonMCP`, from
`ableton-mcp-extended`) that opens a TCP socket and prints
`AbletonMCP: Listening for commands on port 9877`. Two clients talk to it:

- **This project's Python** (`ableton_ai.ableton_client.AbletonClient`) connects
  **directly** to that socket on port **9877**. This is all the smoke test needs
  — just Live + the enabled Control Surface. No extra server process.
- **Claude Code's MCP tools** (interactive) go through the extended
  `MCP_Server/server.py`, which itself connects to the same 9877 socket. Only
  needed for interactive tool use, not for the Python pipeline.

```
                         ┌────────────────────────── Ableton Live (Mac) ──────────┐
ableton_ai.AbletonClient ──TCP 9877──▶  AbletonMCP Remote Script (Control Surface) │
Claude Code ──MCP──▶ server.py ──TCP 9877──▶            (same socket)               │
                         └────────────────────────────────────────────────────────┘
```

## Prerequisites (Mac)

- [ ] Ableton Live **11 or newer** (any edition)
- [ ] Python **3.10+**
- [ ] Git
- [ ] This project checked out on the Mac
- [ ] `repos/ableton-mcp-extended` present (source of the Remote Script)

## Step 1 — Install the AbletonMCP Remote Script

Ableton loads control scripts from a per-user directory. On **macOS**:

```
~/Library/Preferences/Ableton/Live <version>/User Remote Scripts/
```

(Finder → `Cmd+Shift+G` → paste `~/Library/Preferences/Ableton/`, open your Live
version folder, then `User Remote Scripts`.)

1. Create a folder there named **`AbletonMCP`**.
2. Copy `repos/ableton-mcp-extended/AbletonMCP_Remote_Script/__init__.py` into it.

Result:
```
User Remote Scripts/
└── AbletonMCP/
    └── __init__.py
```

> Once we port handlers from `ableton-mcp-pro` (F4/F6/F8), this is the file that
> gets the added command branches — re-copy it after each port. (ADR-0001.)
> The **F4 port** (six clip-editing handlers) is specified in
> `docs/clip-editing.md`.

## Step 2 — Enable it in Live

1. Open (or restart) Ableton Live.
2. **Preferences** (`Cmd+,`) → **Link, Tempo & MIDI**.
3. In an empty **Control Surface** slot, choose **AbletonMCP**.
4. Set its **Input** and **Output** to **None**.
5. Close Preferences.

You should see in Live's status bar:
`AbletonMCP: Listening for commands on port 9877`.

## Step 3 — Confirm the connection (non-destructive)

From the project root on the Mac:

```bash
python tests/integration/smoke_connection.py
```

Expected (values will match your set):
```
✔ Connected to Ableton at localhost:9877
  tempo:          126.0
  time signature: 4/4
  transport:      stopped
  tracks:         2
    [0] 'Bass' (midi) — 1 device(s), 1 clip(s)
    [1] 'Drums' (midi) — 0 device(s), 0 clip(s)
  device params:  track 0 device 0 → 15 parameter(s)

OK — connection and read-back confirmed (non-destructive).
```

This reads only — it creates, renames, and deletes **nothing**. Options:

- `--host <ip> --port <n>` — if Live runs on a different host/port.
- `--with-transport` — also start/stop playback and confirm the reported state
  changes (transport only; no content touched).
- `--json` — print the raw report as JSON.

Exit code `0` = confirmed, `2` = could not reach/confirm.

**This successful run on the Mac is the Feature 2 live checkpoint.** Capture it
under `docs/evidence/ableton-connection/`.

## Step 4 (optional) — Register the MCP server for Claude Code

Only needed for Claude's interactive Ableton tools (not for the Python pipeline):

```bash
claude mcp add ableton -- python /absolute/path/to/repos/ableton-mcp-extended/MCP_Server/server.py
claude mcp list   # should show: ableton - ✔ Connected
```

(Install its deps first: `cd repos/ableton-mcp-extended && pip install -e .`.)

## Troubleshooting

The client emits one-line, actionable errors. Map them here:

| Message | Cause | Fix |
|---|---|---|
| `Cannot reach Ableton at …:9877 (ConnectionRefusedError)` | Live not running, or Control Surface not enabled (socket closed) | Start Live; enable **AbletonMCP** in Preferences (Step 2); confirm the "Listening on port 9877" status message |
| `Cannot reach Ableton at …:9877 (timeout)` | Wrong host, or a firewall between machines | Check `--host`/`--port`; if Live is on another machine, allow inbound 9877 |
| `Ableton closed the connection before replying` | Remote Script folder/structure wrong (loaded but faulty) | Verify `AbletonMCP/__init__.py` layout (Step 1); restart Live |
| `Could not parse Ableton's reply …` | Remote-script / server version mismatch | Re-copy the current `__init__.py`; restart Live |
| `Ableton did not respond within …s` | A long operation, or Live is busy/modal | Dismiss any Live dialog; retry; the read is safe to repeat |
| `Ableton refused '<cmd>': …` | Command reached Live but was rejected (e.g. bad index) | Read the message — it's Live's own reason |

## Notes

- Port **9877** (TCP). The UDP hybrid server is **not** used in v1 (spec §5.3).
- The Python client is pure-stdlib and portable; no packages needed to run the
  smoke test — only Live + the enabled Control Surface.

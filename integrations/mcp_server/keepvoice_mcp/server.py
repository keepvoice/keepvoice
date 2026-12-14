"""Keepvoice MCP server - thin wrapper over `core.tools`.

Exposes 12 tools an agent can call to drive Keepvoice: text-to-speech,
voice cloning, voice design, transcription, and library management. Every
tool is a near-direct passthrough to a function in
`core.tools`; the heavy lifting (auto-launching the desktop app, switching
which ML model is resident, persisting WAVs to disk) lives there.

The server also ships its own usage guidance so a connected agent knows how
to use Keepvoice *well*, not just which tools exist: the tool descriptions
carry the call-time judgment (cold-start cost, batch-by-service), and the
full recipes/gotchas playbook is exposed as an MCP
resource (`keepvoice://guide`) and a prompt (`keepvoice_guide`). No extra
install is needed on the client side - it travels with the connection.

Audio is NEVER returned inline. Generated WAVs can be 500KB-5MB; we return
the absolute file path plus a one-line summary. Agents can read or play
the file from the path if they need to.
"""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import (
    GetPromptResult,
    Prompt,
    PromptMessage,
    Resource,
    TextContent,
    Tool,
)
from pydantic import AnyUrl

# `core` resolves either via wheel-installed top-level package or via the
# sys.path shim in keepvoice_mcp/__init__.py for editable installs.
from core import tools as keepvoice_tools  # type: ignore
from core.client import BackendError  # type: ignore
from core.launcher import LaunchError  # type: ignore
from core.types import GenerateResult, HistoryItem, Profile, Voice  # type: ignore

log = logging.getLogger("keepvoice_mcp")

server: Server = Server("keepvoice-mcp")


# ---------------------------------------------------------------------------
# serialization helpers
# ---------------------------------------------------------------------------

def _to_jsonable(obj: Any) -> Any:
    """Convert dataclasses / lists / Paths into something json.dumps handles."""
    if is_dataclass(obj):
        return {k: _to_jsonable(v) for k, v in asdict(obj).items()}
    if isinstance(obj, list):
        return [_to_jsonable(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, Path):
        return str(obj)
    return obj


def _text(payload: Any) -> list[TextContent]:
    """Wrap a payload as a single TextContent block, JSON-encoded if not str."""
    if isinstance(payload, str):
        body = payload
    else:
        body = json.dumps(_to_jsonable(payload), indent=2, ensure_ascii=False, default=str)
    return [TextContent(type="text", text=body)]


def _err(msg: str) -> list[TextContent]:
    return [TextContent(type="text", text=f"Error: {msg}")]


def _summary_line(result: GenerateResult, label: str) -> str:
    duration = result.duration_sec
    if duration is None:
        # Estimate from WAV bytes: assume 24kHz mono int16 (~48 KB/s).
        # Backend uses 24kHz; this is rough but close enough for a hint.
        approx = max(0.0, len(result.audio_bytes) / 48000.0)
        dur_str = f"~{approx:.1f}s"
    else:
        dur_str = f"{duration:.1f}s"
    return f"{label} ({dur_str}) saved to {result.audio_path}"


def _result_payload(result: GenerateResult, label: str) -> dict:
    return {
        "summary": _summary_line(result, label),
        "audio_path": result.audio_path,
        "duration_sec": result.duration_sec,
        "bytes": len(result.audio_bytes),
        "record_id": result.record_id,
        "metadata": result.metadata,
    }


# ---------------------------------------------------------------------------
# tool registry - name, description, JSON schema
# ---------------------------------------------------------------------------

TOOLS: list[Tool] = [
    Tool(
        name="keepvoice_list_voices",
        description=(
            "List every voice available in Keepvoice (built-in + your "
            "custom cloned voices). Call once and reuse the result for the "
            "conversation - the list rarely changes within a session."
        ),
        inputSchema={"type": "object", "properties": {}, "additionalProperties": False},
    ),
    Tool(
        name="keepvoice_generate_speech",
        description=(
            "Generate speech from text using a built-in voice. Returns the "
            "path to a WAV file on disk. The first call after the app launches "
            "may take ~45s while it cold-starts and loads the TTS model; later "
            "calls are quick. Requires an active account (see keepvoice_account_status)."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Text to synthesize."},
                "voice": {
                    "type": "string",
                    "description": "Built-in voice id or name (default: Narrator).",
                    "default": "Narrator",
                },
                "language": {
                    "type": "string",
                    "description": "BCP-47-ish language code (default: en-us).",
                    "default": "en-us",
                },
                "style": {
                    "type": ["string", "null"],
                    "description": (
                        "Optional delivery instruction such as 'very happy' or "
                        "'speak in a slow whisper'."
                    ),
                    "default": None,
                },
            },
            "required": ["text"],
            "additionalProperties": False,
        },
    ),
    Tool(
        name="keepvoice_generate_with_profile",
        description=(
            "Generate speech using a saved cloned voice profile. Pass a "
            "profile_id from keepvoice_list_voices (custom voices) or from a fresh "
            "keepvoice_clone_voice call."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Text to synthesize."},
                "profile_id": {
                    "type": "integer",
                    "description": "Profile id from keepvoice_list_voices (custom voices).",
                },
                "language": {"type": "string", "default": "en-us"},
                "style": {
                    "type": ["string", "null"],
                    "description": "Optional delivery instruction.",
                    "default": None,
                },
            },
            "required": ["text", "profile_id"],
            "additionalProperties": False,
        },
    ),
    Tool(
        name="keepvoice_clone_voice",
        description=(
            "Clone a voice from a reference audio recording (mp3/wav). Give it "
            "10-30s of clean single-speaker speech for a good clone; shorter "
            "samples produce flaky profiles. Returns the new profile - reuse "
            "its id with keepvoice_generate_with_profile."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "audio_path": {
                    "type": "string",
                    "description": "Absolute path to a reference recording (mp3/wav).",
                },
                "name": {"type": "string", "description": "Display name for the profile."},
                "description": {"type": "string", "default": ""},
                "language": {
                    "type": "string",
                    "description": "Language of the reference recording.",
                    "default": "en",
                },
            },
            "required": ["audio_path", "name"],
            "additionalProperties": False,
        },
    ),
    Tool(
        name="keepvoice_design_voice",
        description=(
            "Generate speech with a voice CREATED from a free-form text "
            "description like 'warm British female voice, mid-30s'."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Text to synthesize."},
                "voice_description": {
                    "type": "string",
                    "description": "Free-form description of the desired voice.",
                },
                "language": {"type": "string", "default": "en-us"},
            },
            "required": ["text", "voice_description"],
            "additionalProperties": False,
        },
    ),
    Tool(
        name="keepvoice_transcribe",
        description=(
            "Transcribe an audio file using the ASR model. Only one ML model is "
            "resident at a time, so interleaving transcribe with speech "
            "calls pays a 5-15s model swap each switch - batch transcriptions "
            "together when you can."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "audio_path": {
                    "type": "string",
                    "description": "Absolute path to the audio file.",
                },
                "max_seconds": {
                    "type": ["number", "null"],
                    "description": "Optional cap on how much audio to process.",
                    "default": None,
                },
            },
            "required": ["audio_path"],
            "additionalProperties": False,
        },
    ),
    Tool(
        name="keepvoice_list_history",
        description="Recent audio generations from the Keepvoice library.",
        inputSchema={
            "type": "object",
            "properties": {
                "limit": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 200,
                    "default": 20,
                },
            },
            "additionalProperties": False,
        },
    ),
    Tool(
        name="keepvoice_download_from_history",
        description="Re-download a past generation by its history record id.",
        inputSchema={
            "type": "object",
            "properties": {
                "record_id": {"type": "integer", "description": "History row id."},
            },
            "required": ["record_id"],
            "additionalProperties": False,
        },
    ),
    Tool(
        name="keepvoice_account_status",
        description=(
            "Report the account state you need before generating: whether the "
            "user has a paid Mac App Store purchase or is on the free tier, and "
            "how many free generations remain (generations_remaining). tier is "
            "one of paid / free. Never guess the account state - call this. On "
            "the free tier, check it before kicking off a batch so a long job "
            "does not die halfway when generations run out."
        ),
        inputSchema={"type": "object", "properties": {}, "additionalProperties": False},
    ),
    Tool(
        name="keepvoice_free_models",
        description="Free all loaded ML models from memory (useful before idle periods).",
        inputSchema={"type": "object", "properties": {}, "additionalProperties": False},
    ),
    Tool(
        name="keepvoice_current_service",
        description="Which ML service is currently loaded (tts/clone/design/asr/none).",
        inputSchema={"type": "object", "properties": {}, "additionalProperties": False},
    ),
    Tool(
        name="keepvoice_mcp_enabled",
        description=(
            "Check whether the user has the MCP integration enabled in Voice "
            "Studio (Settings -> Integrations). When disabled, generation/IO "
            "tools refuse to run; read-only status tools still work."
        ),
        inputSchema={"type": "object", "properties": {}, "additionalProperties": False},
    ),
]


# Tools exempted from the MCP-enabled gate. Read-only / introspection tools
# stay callable even when MCP is "off" so the agent can explain to the user
# why other tools are refusing, and free_models is a memory-pressure escape
# hatch that should never be gated.
_GATE_EXEMPT: frozenset[str] = frozenset({
    "keepvoice_account_status",
    "keepvoice_current_service",
    "keepvoice_free_models",
    "keepvoice_mcp_enabled",
})


_MCP_DISABLED_MESSAGE = (
    "MCP integration is disabled. Enable it in Keepvoice under "
    "Settings -> Integrations -> 'Enable MCP server', then retry."
)


# ---------------------------------------------------------------------------
# usage guide - the "skill", delivered through MCP. Exposed as a resource
# (keepvoice://guide) and a prompt (keepvoice_guide) so a connected agent
# can pull the recipes and gotchas without the user installing anything. The
# per-call essentials also live in the tool descriptions above; this is the
# fuller playbook for when the agent wants it.
# ---------------------------------------------------------------------------

_GUIDE_URI = "keepvoice://guide"
_GUIDE_PROMPT = "keepvoice_guide"

_GUIDE = """\
# Driving Keepvoice well

You have 12 `keepvoice_*` tools. This is how to use them without annoying the user.

## First, orient
- Call `keepvoice_account_status` before generating. `tier` is `paid` (no limit) or
  `free` (App Store free tier - `generations_remaining` of `generations_limit`
  left; generation fails at 0). Never guess this.
- Call `keepvoice_list_voices` once and reuse the result for the conversation.

## Recipes
- "Make me a voiceover": list voices once, pick a fitting built-in (e.g.
  Storyteller for narration, Newscaster for clean reads), then
  `keepvoice_generate_speech`. Return the file path it emits.
- "Clone my voice": confirm a path to 10-30s of clean speech, call
  `keepvoice_clone_voice`, then use the returned profile id with
  `keepvoice_generate_with_profile` for every later line.
- "Design a voice from a description": `keepvoice_design_voice` with a free-form
  description like "warm British woman, late 30s".

## Performance gotchas
- Cold start: the first call after launch can take ~45s; later calls are fast.
- One model at a time: switching between speech / transcribe reloads a
  model (5-15s each). Batch like-with-like calls; don't interleave services.

## Access & failures
- Generation needs an active paid account or unspent free-tier generations. On
  `license_inactive` / `mas_free_limit_reached`, call `keepvoice_account_status` and
  walk the user through purchasing in the desktop app.
- If every tool says "MCP integration is disabled", the user turned the toggle
  off. Ask them to enable it in Keepvoice → Settings → Integrations. Status
  tools (account, current service, mcp_enabled) still work meanwhile.
- Audio is returned as a file path on disk, never inline. Hand the path back.
"""


# ---------------------------------------------------------------------------
# tool dispatch - every handler runs in a worker thread because core.tools is
# blocking (HTTP + heavy generation calls).
# ---------------------------------------------------------------------------

def _dispatch_sync(name: str, args: dict) -> Any:
    """Synchronous tool dispatch. Returns the JSON-serializable payload."""
    if name == "keepvoice_list_voices":
        voices: list[Voice] = keepvoice_tools.list_voices()
        return {"count": len(voices), "voices": voices}

    if name == "keepvoice_generate_speech":
        result = keepvoice_tools.generate_speech(
            text=args["text"],
            voice=args.get("voice", "Narrator"),
            language=args.get("language", "en-us"),
            style=args.get("style"),
        )
        return _result_payload(result, "Generated speech")

    if name == "keepvoice_generate_with_profile":
        result = keepvoice_tools.generate_with_profile(
            text=args["text"],
            profile_id=int(args["profile_id"]),
            language=args.get("language", "en-us"),
            style=args.get("style"),
        )
        return _result_payload(result, "Generated speech (cloned voice)")

    if name == "keepvoice_clone_voice":
        profile: Profile = keepvoice_tools.clone_voice(
            audio_path=args["audio_path"],
            name=args["name"],
            description=args.get("description", ""),
            language=args.get("language", "en"),
        )
        return {"summary": f"Cloned voice profile #{profile.id} '{profile.name}' created.", "profile": profile}

    if name == "keepvoice_design_voice":
        result = keepvoice_tools.design_voice(
            text=args["text"],
            voice_description=args["voice_description"],
            language=args.get("language", "en-us"),
        )
        return _result_payload(result, "Generated speech (designed voice)")

    if name == "keepvoice_transcribe":
        max_seconds = args.get("max_seconds")
        text = keepvoice_tools.transcribe(
            audio_path=args["audio_path"],
            max_seconds=float(max_seconds) if max_seconds is not None else None,
        )
        return {"transcript": text, "chars": len(text)}

    if name == "keepvoice_list_history":
        items: list[HistoryItem] = keepvoice_tools.list_history(limit=int(args.get("limit", 20)))
        return {"count": len(items), "items": items}

    if name == "keepvoice_download_from_history":
        path = keepvoice_tools.download_from_history(record_id=int(args["record_id"]))
        return {
            "summary": f"Re-saved history #{args['record_id']} to {path}",
            "audio_path": str(path),
        }

    if name == "keepvoice_account_status":
        return keepvoice_tools.account_status()

    if name == "keepvoice_free_models":
        keepvoice_tools.free_models()
        return {"summary": "All ML models freed from memory."}

    if name == "keepvoice_current_service":
        svc = keepvoice_tools.current_service()
        return {"service": svc.value if hasattr(svc, "value") else str(svc)}

    if name == "keepvoice_mcp_enabled":
        enabled = keepvoice_tools.is_mcp_enabled()
        return {
            "enabled": enabled,
            "summary": (
                "MCP integration is enabled."
                if enabled
                else "MCP integration is disabled in Keepvoice Settings."
            ),
        }

    raise ValueError(f"unknown tool: {name}")


# ---------------------------------------------------------------------------
# MCP handlers
# ---------------------------------------------------------------------------

@server.list_tools()
async def _list_tools() -> list[Tool]:
    return TOOLS


@server.list_resources()
async def _list_resources() -> list[Resource]:
    return [
        Resource(
            uri=AnyUrl(_GUIDE_URI),
            name="Keepvoice usage guide",
            description=(
                "Recipes, timing, and gotchas for driving Keepvoice well "
                "(voiceovers, cloning, the free-tier limit)."
            ),
            mimeType="text/markdown",
        )
    ]


@server.read_resource()
async def _read_resource(uri: AnyUrl) -> str:
    if str(uri) == _GUIDE_URI:
        return _GUIDE
    raise ValueError(f"unknown resource: {uri}")


@server.list_prompts()
async def _list_prompts() -> list[Prompt]:
    return [
        Prompt(
            name=_GUIDE_PROMPT,
            description="How to drive Keepvoice well: recipes, timing, and gotchas.",
        )
    ]


@server.get_prompt()
async def _get_prompt(name: str, arguments: dict | None) -> GetPromptResult:
    if name == _GUIDE_PROMPT:
        return GetPromptResult(
            description="Keepvoice usage guide",
            messages=[
                PromptMessage(
                    role="user",
                    content=TextContent(type="text", text=_GUIDE),
                )
            ],
        )
    raise ValueError(f"unknown prompt: {name}")


@server.call_tool()
async def _call_tool(name: str, arguments: dict | None) -> list[TextContent]:
    args = arguments or {}
    try:
        # Honor the user's Settings -> Integrations toggle. Read-only /
        # introspection tools (account status, current service, free models,
        # the check itself) stay callable so an agent can still explain the
        # situation to the user. The check runs off the event loop because
        # it may hit the backend.
        if name not in _GATE_EXEMPT:
            try:
                enabled = await asyncio.to_thread(keepvoice_tools.is_mcp_enabled)
            except (BackendError, LaunchError):
                # If we can't reach the backend to check the toggle, fall
                # through and let the actual tool call surface the real
                # error rather than a misleading "disabled" message.
                enabled = True
            if not enabled:
                return _err(_MCP_DISABLED_MESSAGE)

        # Run blocking core.tools call off the event loop.
        payload = await asyncio.to_thread(_dispatch_sync, name, args)
    except BackendError as e:
        return _err(f"Keepvoice backend error ({e.status}): {e.detail}")
    except LaunchError as e:
        return _err(f"Could not start the Keepvoice app: {e}")
    except FileNotFoundError as e:
        return _err(f"File not found: {e}")
    except ValueError as e:
        return _err(str(e))
    except Exception as e:  # noqa: BLE001
        log.exception("tool %s failed", name)
        return _err(f"{type(e).__name__}: {e}")

    return _text(payload)


# ---------------------------------------------------------------------------
# entry point
# ---------------------------------------------------------------------------

async def _run_async() -> None:
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options(),
        )


def run() -> None:
    """Block-run the MCP stdio server. Called by `keepvoice_mcp.main()`."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(name)s %(levelname)s %(message)s",
    )
    try:
        asyncio.run(_run_async())
    except KeyboardInterrupt:
        pass
    finally:
        try:
            keepvoice_tools.shutdown()
        except Exception:  # noqa: BLE001
            pass

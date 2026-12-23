# Keepvoice Integrations

> **For the old Voice Studio app only.** These packages do not work with the new Keepvoice app.
> Keepvoice has its own MCP server, skill and command line tool inside the app: open Settings, Agents,
> or see [aiaudiogen.com/developers](https://aiaudiogen.com/developers). The app isn't out yet; you can save your place at
> [aiaudiogen.com](https://aiaudiogen.com).

Two ways for AI agents and shell scripts to drive Keepvoice: a Model
Context Protocol server (for Claude Desktop, Claude Code, Cursor, Continue,
or any MCP client) and a CLI (for shell scripts, Makefiles, CI runners,
ffmpeg pipelines, etc.). Both share the same underlying Python package so
adding a feature in one shows up in the other for free.

```
integrations/
├── core/                     # shared HTTP client, launcher, service manager, tool functions
├── mcp_server/               # Python MCP server (keepvoice-mcp)
└── cli/                      # Python typer CLI (keepvoice)
```

## Why two?

| Use case | Reach for |
|---|---|
| You're inside Claude Desktop / Claude Code / Cursor and want the agent to call Keepvoice for you | **MCP server** - tools auto-discovered, structured arguments, return-value typing |
| You're writing a bash/zsh script, GitHub Actions workflow, or piping output into jq / ffmpeg | **CLI** - one binary, one flag-set, composable |
| You're a Python script and want to import directly | `import core` from this directory and call `core.tools.generate_speech(...)` etc. |

Both run locally on the same machine as the Keepvoice app and talk to its
local backend over `http://127.0.0.1:58391`. The MCP server and the CLI each
auto-launch the desktop app if it isn't already running.

## Architecture

```
            ┌──────────────────────────────────────────────┐
            │  Agent (Claude Desktop / Cursor / shell)     │
            └─────────┬──────────────────┬─────────────────┘
                      │                  │
              MCP tools             CLI commands
                      │                  │
            ┌─────────▼──────┐  ┌────────▼────────┐
            │  keepvoice-    │  │   keepvoice-    │
            │     mcp        │  │      cli        │
            └─────────┬──────┘  └────────┬────────┘
                      │                  │
                      └────────┬─────────┘
                               │
                      ┌────────▼─────────┐
                      │      core/       │
                      │  client.py       │  HTTP client
                      │  launcher.py     │  auto-launch + port discovery
                      │  service_manager │  ⭐ one-service-at-a-time
                      │  tools.py        │  high-level tool functions
                      │  types.py        │  Service enum + dataclasses
                      └────────┬─────────┘
                               │
                      ┌────────▼─────────┐
                      │  Keepvoice    │
                      │  desktop app     │  local backend, 127.0.0.1:58391
                      └──────────────────┘
```

## The "one service at a time" guarantee

Keepvoice runs four distinct heavy ML pipelines:

| Service | Purpose | Approx footprint |
|---|---|---|
| `tts` | Text to speech | 3-4 GB |
| `clone` | Voice cloning | 1.5-2 GB |
| `design` | Voice design | 3-4 GB |
| `asr` | Speech recognition | 0.5-1 GB |

Loading two simultaneously OOMs most laptops without a discrete GPU. The
integration enforces strict mutual exclusion:

1. **Core** - `ServiceManager` tracks which service is currently warm and
   only swaps when the next call needs a different one. Consecutive calls
   to the same service are free.
2. **Tools** - every `core.tools.*` function wraps its body in
   `with manager.using(Service.X):`. Callers never have to think about it.

The desktop app exposes an atomic switch endpoint so swaps unload everything
except the target, then warm the target; older builds fall back to an unload
plus lazy load on the next request. Slower, but correct.

## Installation

### MCP server (Claude Desktop / Claude Code)

```bash
# Zero-install, recommended
uvx keepvoice-mcp

# Or install once
pip install keepvoice-mcp
```

Add to `~/Library/Application Support/Claude/claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "keepvoice": {
      "command": "uvx",
      "args": ["keepvoice-mcp"]
    }
  }
}
```

Restart Claude Desktop. The 12 `keepvoice_*` tools appear in the agent's tool palette.

For Claude Code: `claude mcp add keepvoice -- uvx keepvoice-mcp`
(see `mcp_server/README.md` for the full Claude Code recipe).

### CLI (shell scripts)

```bash
# Recommended for end users (isolates deps)
pipx install keepvoice-cli

# Or
pip install keepvoice-cli
```

Then:

```bash
keepvoice voices
keepvoice say "Hello world" --voice Narrator --out hello.wav
```

See `cli/README.md` for the full 14-command surface.

## Build from source

Both packages are pure-Python and share `core/`, one level up, which Hatch
pulls into the wheel via `[tool.hatch.build.targets.wheel.force-include]`
(`"../core" = "core"`). Build the wheel from source (the sdist does not carry
`core/`):

```bash
cd integrations/mcp_server   # or integrations/cli
uv build --wheel
```

## Skills

For users inside Claude Code, Cursor, or Codex, this repo also ships two
skills that walk the agent through using each integration:

- `keepvoice-mcp` - install + recipes for the MCP server
- `keepvoice-cli` - install + recipes for the CLI

Install them with `npx skills add https://github.com/keepvoice/keepvoice --skill keepvoice-mcp --skill keepvoice-cli`, or copy a folder from `../skills/` into your agent's skills directory.

## Tool surface (parity)

Every capability exists in both the MCP server and the CLI, mapped 1:1:

| Capability | MCP tool | CLI command |
|---|---|---|
| List voices | `keepvoice_list_voices` | `keepvoice voices` |
| Text to speech | `keepvoice_generate_speech` | `keepvoice say <text>` |
| Speech with cloned voice | `keepvoice_generate_with_profile` | `keepvoice say-with-profile` |
| Clone a voice | `keepvoice_clone_voice` | `keepvoice clone <audio>` |
| Design voice from prompt | `keepvoice_design_voice` | `keepvoice design <text> --as "..."` |
| Transcribe audio | `keepvoice_transcribe` | `keepvoice transcribe <audio>` |
| List history | `keepvoice_list_history` | `keepvoice history` |
| Re-download from history | `keepvoice_download_from_history` | `keepvoice download <id>` |
| Account status | `keepvoice_account_status` | `keepvoice account` |
| Free models | `keepvoice_free_models` | `keepvoice free` |
| Currently loaded service | `keepvoice_current_service` | `keepvoice status` |

(The CLI also has `keepvoice profiles` and `keepvoice delete <id>`.)

## Environment variables

| Var | Default | Effect |
|---|---|---|
| `KEEPVOICE_BACKEND_HOST` | `127.0.0.1` | Backend host |
| `KEEPVOICE_BACKEND_PORT` | `58391` | Backend port |
| `KEEPVOICE_API_TOKEN` | unset | Explicit API token for an auth-enabled backend (overrides automatic discovery, see below) |
| `KEEPVOICE_LAUNCH_TIMEOUT` | `45` | How long to wait for an auto-launched app to become ready (seconds) |
| `KEEPVOICE_APP_PATH` | unset | Override the auto-detected the Keepvoice app path |
| `KEEPVOICE_OUTPUT_DIR` | `~/Documents/Keepvoice/integrations-out` | Where generated WAV files land when no explicit `--out` is given |

## API-token auth

When Keepvoice is running in a mode that requires an API token, every
request except `/health` must carry that token via the `X-VS-Token` header.
`core/auth.py` makes this invisible to users - the client resolves a token in
this order and attaches it automatically:

1. `KEEPVOICE_API_TOKEN` env var (explicit override)
2. The token `core/launcher.py` generated itself when it auto-launched the
   app (a fresh `secrets.token_hex(32)` injected into the child env)
3. Discovery: the first existing `<data-dir>/api_token` file among the
   candidate data dirs
4. None - no header is sent (open backend)

If a request comes back 401 (token went stale because the app relaunched),
the client re-runs discovery once and retries once before failing with a
message listing the paths it checked.

## Layout reference

```
core/
  __init__.py          public exports (Service, KeepvoiceClient, ServiceManager, ensure_running, BACKEND_PORT, tools)
  types.py             Service enum, Voice / Profile / GenerateResult / HistoryItem dataclasses
  launcher.py          ensure_running(), is_running(), candidate app paths
  auth.py              API-token resolution (env override / launcher token / file discovery)
  client.py            KeepvoiceClient (httpx wrapper) + BackendError, attaches X-VS-Token
  service_manager.py   ServiceManager.using(Service.X) context manager
  tools.py             session(), shutdown(), all generate_* / list_* / clone_* / etc. functions

mcp_server/
  pyproject.toml       hatchling build, force-includes ../core into the wheel
  README.md            install + claude_desktop_config snippet
  keepvoice_mcp/
    __init__.py        main(), sys.path shim for editable installs
    __main__.py        python -m keepvoice_mcp
    server.py          tool registry + asyncio.to_thread dispatch over stdio

cli/
  pyproject.toml       same packaging as MCP server
  README.md            install + 14 command examples + pipe recipes
  keepvoice_cli/
    __init__.py        exposes main()
    __main__.py        python -m keepvoice_cli
    main.py            typer app, all 14 commands, rich progress + tables
```

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `LaunchError: no app bundle found` | the Keepvoice app not installed in a known path | Install it, or set `KEEPVOICE_APP_PATH` to the .app bundle |
| `BackendError 403 mas_free_limit_reached` | Free-tier generations are used up and there's no purchase | Run `keepvoice account` (CLI) or `keepvoice_account_status` (MCP), then purchase in the Keepvoice app |
| First call is slow (5-15s) | Cold model load | Normal. Subsequent same-service calls are fast |
| `BackendError 503 model couldn't be loaded` | The ASR model is missing from the bundled runtime | Reinstall Keepvoice |

For deeper issues, check the Keepvoice app's Console logs
(macOS Console.app → search "Keepvoice").

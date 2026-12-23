# keepvoice-mcp

> **For the old Voice Studio app only.** This package does not work with the new Keepvoice app.
> Keepvoice has its own MCP server, skill and command line tool inside the app: open Settings, Agents,
> or see [aiaudiogen.com/developers](https://aiaudiogen.com/developers). The app isn't out yet; you can save your place at
> [aiaudiogen.com](https://aiaudiogen.com).

An MCP (Model Context Protocol) server that lets agents drive
[Keepvoice](https://aiaudiogen.com), a local desktop app for
text-to-speech, voice cloning, voice design, and transcription. Once
installed, Claude Desktop, Claude Code, Cursor, and any
other MCP-aware client gets 12 audio tools that talk to the Keepvoice
backend running on your machine, plus a built-in usage guide so the agent
knows how to use them well.

## Requirements

- the Keepvoice app installed (download from https://aiaudiogen.com)
- Python 3.11+ (only needed if installing via `pip` - `uvx` ships its own)

The MCP server will auto-launch the Keepvoice app the first time you
call a tool, then poll until the local backend is ready.

## Install

### Option A - `uvx` (recommended)

No global install. Each MCP client launches it on demand:

```bash
uvx keepvoice-mcp
```

### Option B - `pip`

```bash
pip install keepvoice-mcp
keepvoice-mcp   # runs the stdio server (Ctrl+C to exit)
```

### Option C - local checkout

```bash
cd integrations/mcp_server
pip install -e .
```

## Wire it into your MCP client

### Claude Desktop

Edit `~/Library/Application Support/Claude/claude_desktop_config.json`
(macOS) or `%APPDATA%\Claude\claude_desktop_config.json` (Windows) and
add:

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

If you used `pip install` instead of `uvx`:

```json
{
  "mcpServers": {
    "keepvoice": {
      "command": "keepvoice-mcp"
    }
  }
}
```

Restart Claude Desktop. The 12 `keepvoice_*` tools will appear in the tool
palette.

### Claude Code

```bash
claude mcp add keepvoice uvx keepvoice-mcp
```

Or by editing `.claude/mcp_config.json` in your project:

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

## Tools

| Tool                          | What it does                                                                  |
| ----------------------------- | ----------------------------------------------------------------------------- |
| `keepvoice_list_voices`              | List built-in voices and your custom cloned profiles.                         |
| `keepvoice_generate_speech`          | Text-to-speech with a built-in voice. Returns a WAV file path.                |
| `keepvoice_generate_with_profile`    | Text-to-speech using one of your saved cloned voices.                         |
| `keepvoice_clone_voice`              | Clone a voice from a reference recording (mp3/wav).                           |
| `keepvoice_design_voice`             | Generate speech with a voice synthesized from a free-form description.        |
| `keepvoice_transcribe`               | Transcribe an audio file via the ASR model.                                   |
| `keepvoice_list_history`             | Recent generations from the Keepvoice library.                             |
| `keepvoice_download_from_history`    | Re-save a past generation by its history record id.                           |
| `keepvoice_account_status`           | Report account state: paid or free tier, and free generations remaining.       |
| `keepvoice_free_models`              | Free all loaded ML models from memory.                                        |
| `keepvoice_current_service`          | Which ML service is currently loaded (tts/clone/design/asr/none).             |
| `keepvoice_mcp_enabled`              | Whether the MCP integration is enabled in Keepvoice Settings.              |

## Built-in guidance

Beyond the tools, the server exposes its own usage playbook so an agent knows
how to drive Keepvoice well without any extra install:

- an MCP **resource** `keepvoice://guide` (Keepvoice usage guide), and
- an MCP **prompt** `keepvoice_guide`

covering recipes (voiceovers, cloning), timing (cold start, model
swaps), and the free-tier generation limit. The same call-time
essentials are baked into each tool's description, so a client that never reads
resources still gets the important warnings.

## Notes

- **Audio is returned as file paths, not inline bytes.** Generated WAVs
  can be 500 KB to several MB; we hand back the absolute path plus a
  one-line summary. Default output directory is
  `~/Documents/Keepvoice/integrations-out/` (override with
  `KEEPVOICE_OUTPUT_DIR`).
- **One ML pipeline at a time.** Keepvoice loads one model into
  memory at any moment. Calling `keepvoice_generate_speech` then
  `keepvoice_transcribe` back-to-back will incur a model-swap latency
  while the first model unloads and the second loads.
- **Auto-launch.** If Keepvoice isn't running when you call a tool,
  the server spawns it and waits up to 45 seconds for the backend to
  answer `/health` (override with `KEEPVOICE_LAUNCH_TIMEOUT`).
- **Backend port.** Defaults to `127.0.0.1:58391`. Override with
  `KEEPVOICE_BACKEND_HOST` and `KEEPVOICE_BACKEND_PORT`.

## License

MIT

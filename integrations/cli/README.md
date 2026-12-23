# Keepvoice CLI

> **For the old Voice Studio app only.** This package does not work with the new Keepvoice app.
> Keepvoice has its own MCP server, skill and command line tool inside the app: open Settings, Agents,
> or see [aiaudiogen.com/developers](https://aiaudiogen.com/developers). The app isn't out yet; you can save your place at
> [aiaudiogen.com](https://aiaudiogen.com).

A shell-friendly command-line wrapper around [Keepvoice](https://aiaudiogen.com) - text-to-speech, voice cloning, voice design, and transcription, all driven from your terminal. The CLI talks to a locally running Keepvoice desktop app over HTTP, so all processing happens on your machine; no data leaves your computer.

## Installation

End users (recommended):

```bash
pipx install keepvoice-cli
```

Or with regular pip:

```bash
pip install keepvoice-cli
```

After install, the `keepvoice` command is on your PATH. You can also run it as a module:

```bash
python -m keepvoice_cli --help
```

## Requirements

- Python 3.11+
- The Keepvoice desktop app installed (download at [aiaudiogen.com](https://aiaudiogen.com)).
  The CLI auto-launches the app when needed; if it lives somewhere non-standard, set `KEEPVOICE_APP_PATH` to point at the `.app` bundle (macOS) or `.exe` (Windows).

## Commands

All audio-producing commands save WAV files to `~/Documents/Keepvoice/integrations-out/` by default. Override with `--out PATH` per command, or set `KEEPVOICE_OUTPUT_DIR` for a global default.

| Command | What it does | Example |
|---|---|---|
| `voices` | List built-in + cloned voices | `keepvoice voices` |
| `say` | Text-to-speech with a built-in voice | `keepvoice say "Hello world" --voice Narrator` |
| `say-with-profile` | TTS with a saved cloned profile | `keepvoice say-with-profile "Welcome back" --profile-id 3` |
| `clone` | Clone a voice from a reference audio file | `keepvoice clone sample.wav --name "My Voice"` |
| `profiles` | List saved cloned voice profiles | `keepvoice profiles` |
| `design` | Design a voice from a description, then synthesize | `keepvoice design "Hi there" --as "warm British female voice, mid-30s"` |
| `transcribe` | Transcribe an audio file to text | `keepvoice transcribe interview.wav` |
| `history` | List recent generations | `keepvoice history --limit 50` |
| `download` | Re-download a past generation | `keepvoice download 42 --out clip.wav` |
| `delete` | Delete a history record | `keepvoice delete 42 --yes` |
| `account` | Print account state (paid / free tier, free generations left) | `keepvoice account` |
| `status` | Print backend health + loaded service | `keepvoice status` |
| `free` | Manually unload all ML models (free RAM) | `keepvoice free` |

Run `keepvoice <command> --help` for the full flag list of any command.

## JSON output

Pass `--json` before any command to get machine-readable output instead of pretty tables. Useful for piping into `jq` or scripting:

```bash
keepvoice --json voices | jq '.[] | .name'
keepvoice --json profiles | jq '.[] | select(.language == "en") | .id'
keepvoice --json history --limit 100 | jq -r '.[] | [.id, .voice, .text] | @tsv'
keepvoice --json status | jq '.current_service'
```

`--json` is supported on every command, but is most useful on `voices`, `profiles`, `history`, `account`, and `status`.

## Pipe examples

```bash
# Speak the contents of a file
cat speech.txt | xargs -0 keepvoice say --voice Narrator

# Transcribe an audio file and grep for a keyword
keepvoice transcribe meeting.wav | grep -i "action item"

# Delete every history record older than X (with care)
keepvoice --json history --limit 500 \
  | jq -r '.[] | select(.created_at < "2026-01-01") | .id' \
  | xargs -I{} keepvoice delete {} --yes
```

## Notes

- **Auto-launch:** the CLI launches the Keepvoice desktop app on first use. Cold starts can take a few seconds while the app boots. Subsequent commands reuse the running app.
- **Service swaps:** Keepvoice loads only one ML pipeline at a time (TTS, Clone, Design, or ASR). If you switch from `say` to `transcribe`, expect a one-time model-swap delay (~5-15 seconds depending on hardware) the first time the new model loads. Repeated calls to the same command are fast.
- **Memory:** if a long-running shell needs to free RAM (for example, between generations on a memory-constrained machine), call `keepvoice free` to unload everything.
- **Output location:** `--out` writes to the exact path you give. Without `--out`, the CLI prints the absolute path of the auto-saved WAV. Override the auto-save folder with `KEEPVOICE_OUTPUT_DIR=/some/path`.
- **Custom backend port:** if you have multiple Keepvoice installs, set `KEEPVOICE_BACKEND_PORT` to point at the right one (default 58391).

## License

MIT.

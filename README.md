# Keepvoice - Agent Skills, MCP server & CLI

Keepvoice was called Voice Studio until December 2026. The old `voicestudio-mcp` and `voicestudio-cli` packages still work: their last release installs the Keepvoice packages below and keeps the `voicestudio-mcp` and `voicestudio` commands running.

Open integrations for [Keepvoice](https://aiaudiogen.com) - AI text-to-speech, voice cloning, voice design, and transcription that run locally on your Mac. This repo holds three ways to drive Keepvoice from your tools, plus the shared source they're built on:

| Folder | What it is | Ships as |
|---|---|---|
| [`skills/`](skills/) | Portable [Agent Skills](https://github.com/vercel-labs/skills) - `keepvoice-mcp` and `keepvoice-cli` - that teach Claude Code, Cursor, Codex, and other agents how to use Keepvoice. | `SKILL.md` folders |
| [`integrations/mcp_server/`](integrations/mcp_server/) | The MCP server - Keepvoice's audio tools as native MCP tools for any MCP client. | [`keepvoice-mcp`](https://pypi.org/project/keepvoice-mcp/) on PyPI |
| [`integrations/cli/`](integrations/cli/) | The `keepvoice` command for shell scripts, batch jobs, and CI. | [`keepvoice-cli`](https://pypi.org/project/keepvoice-cli/) on PyPI |
| [`integrations/core/`](integrations/core/) | The shared HTTP client, launcher, and one-service-at-a-time manager both wrappers build on. | (bundled into each package) |

The skill carries the workflow; the MCP server and CLI carry the actions - so agents without skills still work from the package alone.

## Install the skills

With the [`skills`](https://github.com/vercel-labs/skills) CLI (recommended):

```bash
npx skills add https://github.com/keepvoice/keepvoice --skill keepvoice-mcp --skill keepvoice-cli
```

Add `-g` to install globally (`~/.claude/skills`), or `-a cursor` / `-a codex` to target another agent. Drop either `--skill` flag to install just one.

Or add it as a Claude Code plugin marketplace:

```bash
/plugin marketplace add keepvoice/keepvoice
/plugin install keepvoice@keepvoice-skills
```

Or copy a skill folder into your agent's skills directory by hand:

```bash
git clone https://github.com/keepvoice/keepvoice
cp -r keepvoice/skills/keepvoice-mcp ~/.claude/skills/
cp -r keepvoice/skills/keepvoice-cli ~/.claude/skills/
```

## Install the MCP server

```bash
uvx keepvoice-mcp          # zero-install, runs from cache
# or
pip install keepvoice-mcp
```

Wire it into Claude Code:

```bash
claude mcp add keepvoice -- uvx keepvoice-mcp
```

See [`skills/keepvoice-mcp/SKILL.md`](skills/keepvoice-mcp/SKILL.md) for Claude Desktop / Cursor config and the full tool list.

## Install the CLI

```bash
pipx install keepvoice-cli
keepvoice say "Hello from Keepvoice" --voice Storyteller
```

See [`skills/keepvoice-cli/SKILL.md`](skills/keepvoice-cli/SKILL.md) for every command and recipe.

## Build from source

The two packages share `integrations/core/`, pulled in at build time via Hatch `force-include`. Build the wheel from source (not from the sdist):

```bash
cd integrations/mcp_server && uv build --wheel   # or integrations/cli
```

## Requirements

macOS 12+ on Apple Silicon, [the Keepvoice app](https://aiaudiogen.com) installed, and an active subscription, trial, or unspent free-tier generations. Everything talks to the app's local sidecar on `127.0.0.1:58391`; without the desktop app installed, the tools do not work.

## Docs

Full developer docs live at **[aiaudiogen.com/developers](https://aiaudiogen.com/developers)**.

## License

MIT - see [LICENSE](LICENSE).

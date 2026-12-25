# Keepvoice agent tools

[Keepvoice](https://www.aiaudiogen.com/) is a Mac app for text to speech, voice cloning, voice design, meeting recording and transcription. It runs on your Mac.

**The MCP server, the agent skill and the `keepvoice` command line tool now come inside the Keepvoice app.** There is nothing to install from this repo or from PyPI.

[Download Keepvoice for Mac](https://www.aiaudiogen.com/download) and try it free: you get 12 free generations and don't need an account. After that, Keepvoice Pro is a one-time purchase. It needs a Mac with Apple silicon (M1 or later) and macOS 15 or later.

## Set up your agent

Once you have the app, open Settings, Agents. It shows the setup for Claude Code, Codex, Cursor and other MCP clients, and installs the command line tool and the skill.

The steps, the tool list and the commands are at [aiaudiogen.com/developers](https://www.aiaudiogen.com/developers).

## What is in this repo

This is the source of the older Python packages, `keepvoice-mcp` and `keepvoice-cli`, and their two skills. They were made for Voice Studio, the app Keepvoice replaced, and **they don't work with the new Keepvoice app**.

| Folder | What it is |
|---|---|
| [`integrations/mcp_server/`](integrations/mcp_server/) | The old MCP server, [`keepvoice-mcp`](https://pypi.org/project/keepvoice-mcp/) on PyPI |
| [`integrations/cli/`](integrations/cli/) | The old command line tool, [`keepvoice-cli`](https://pypi.org/project/keepvoice-cli/) on PyPI |
| [`integrations/core/`](integrations/core/) | Code both packages share |
| [`skills/`](skills/) | The old `keepvoice-mcp` and `keepvoice-cli` skills |

If you still use Voice Studio, the packages keep working with it. Their setup is in [`integrations/README.md`](integrations/README.md).

## Moving from the old packages

Remove the old server from your agent and uninstall the old command, so they don't clash with the ones in the app:

```bash
claude mcp remove keepvoice
pipx uninstall keepvoice-cli
```

Then follow the setup in Settings, Agents.

## License

MIT, see [LICENSE](LICENSE).

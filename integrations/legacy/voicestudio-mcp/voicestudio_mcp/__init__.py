"""voicestudio-mcp is now keepvoice-mcp. This shim keeps the old `voicestudio-mcp` command working."""

import sys


def main() -> None:
    print(
        "voicestudio-mcp is now keepvoice-mcp (Voice Studio was renamed Keepvoice). "
        "This command still works. To switch: uvx keepvoice-mcp.",
        file=sys.stderr,
    )
    from keepvoice_mcp import main as _main

    _main()

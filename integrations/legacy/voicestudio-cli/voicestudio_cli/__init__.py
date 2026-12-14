"""voicestudio-cli is now keepvoice-cli. This shim keeps the old `voicestudio` command working."""

import sys


def main() -> None:
    print(
        "voicestudio is now keepvoice-cli (Voice Studio was renamed Keepvoice). "
        "This command still works. To switch: pipx install keepvoice-cli, then run keepvoice.",
        file=sys.stderr,
    )
    from keepvoice_cli import main as _main

    _main()

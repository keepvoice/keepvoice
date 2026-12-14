# voicestudio-cli is now keepvoice-cli

Voice Studio is now called Keepvoice, and its command-line tool moved to [keepvoice-cli](https://pypi.org/project/keepvoice-cli/).

This last release of `voicestudio-cli` installs `keepvoice-cli` and keeps the `voicestudio` command working, so existing setups do not break. It prints a one-line rename notice to stderr.

To switch: pipx install keepvoice-cli, then run keepvoice.

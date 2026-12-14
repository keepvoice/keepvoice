"""API-token resolution for the Keepvoice backend.

Backends launched with an API token require every request (except /health)
to carry it in the `X-VS-Token` header. Such a backend writes the token to
`<DATA_DIR>/api_token` at startup so local integrations can discover it. A
backend launched without a token is fully open and ignores the header.

Resolution order (first hit wins):
  1. KEEPVOICE_API_TOKEN env var - explicit override.
  2. A token our own launcher generated when it spawned the backend.
  3. Discovery: read `<dir>/api_token` from the candidate data dirs
     (KEEPVOICE_DATA_DIR, the Application Support dir, the Mac App Store
     sandbox container), first existing file wins.
  4. None - send no header; the backend is assumed open.

Keepvoice was called Voice Studio. The current app build still names its
data folder "Voice Studio" and reads the `X-VS-Token` header, so those are
still checked after the Keepvoice names. The container folder comes from the
app's bundle id, which Apple never lets an app change.
"""

from __future__ import annotations

import os
from pathlib import Path

TOKEN_FILE_NAME = "api_token"

# Data folder names, newest first. "Voice Studio" is what the current app
# build uses; drop it once the Keepvoice app ships with the new name.
_APP_DIR_NAMES = ("Keepvoice", "Voice Studio")

# The Mac App Store build runs sandboxed, so its data dir lives inside the
# app's container. The container name is the bundle id, which cannot change.
_MAS_CONTAINER_SUPPORT_DIR = (
    Path.home()
    / "Library"
    / "Containers"
    / "com.voicestudio.private.appstore"
    / "Data"
    / "Library"
    / "Application Support"
)

# Token handed to us by launcher.ensure_running() when it spawned the
# backend itself. Takes precedence over file discovery - no I/O needed.
_launcher_token: str | None = None


def set_launcher_token(token: str) -> None:
    """Record the token the launcher injected into a backend it spawned."""
    global _launcher_token
    _launcher_token = token


def _candidate_data_dirs() -> list[Path]:
    """Every data dir the app might use, in priority order."""
    dirs: list[Path] = []
    env_dir = os.environ.get("KEEPVOICE_DATA_DIR")
    if env_dir:
        dirs.append(Path(env_dir).expanduser())
    support = Path.home() / "Library" / "Application Support"
    for name in _APP_DIR_NAMES:
        dirs.append(support / name)
        dirs.append(_MAS_CONTAINER_SUPPORT_DIR / name)
    return dirs


def candidate_token_paths() -> list[Path]:
    """Every place a backend might have written its api_token file, in
    priority order. Paths are returned whether or not they exist."""
    paths: list[Path] = []
    seen: set[Path] = set()
    for d in _candidate_data_dirs():
        p = d / TOKEN_FILE_NAME
        if p not in seen:
            seen.add(p)
            paths.append(p)
    return paths


def discover_token() -> str | None:
    """Read the first existing api_token file among the candidates.

    Returns None when no backend has written a token (open backend, or no
    backend at all)."""
    for path in candidate_token_paths():
        try:
            if path.is_file():
                token = path.read_text(encoding="utf-8").strip()
                if token:
                    return token
        except OSError:
            continue
    return None


def resolve_token() -> str | None:
    """Full resolution: env override → launcher-generated → file discovery."""
    env_token = os.environ.get("KEEPVOICE_API_TOKEN")
    if env_token and env_token.strip():
        return env_token.strip()
    if _launcher_token:
        return _launcher_token
    return discover_token()


def auth_failure_message() -> str:
    """Human-readable explanation for a persistent 401."""
    paths = ", ".join(str(p) for p in candidate_token_paths())
    return (
        "backend requires an API token; is Keepvoice running? "
        f"token discovery failed at {paths}. Set KEEPVOICE_API_TOKEN to the "
        "backend's token to override discovery."
    )

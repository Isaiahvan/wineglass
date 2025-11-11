"""WineGlasses SaaS Application - Multi-tenant OrderPort Dashboard."""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path

try:  # Python 3.11+
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - fallback for older runtimes
    import tomli as tomllib  # type: ignore[no-redef]

__version__ = "2.0.0"


def _merge_secret_mapping(mapping: Mapping[str, object], *, prefix: str = "") -> None:
    """Copy Streamlit secrets into environment variables for legacy consumers."""
    for key, value in mapping.items():
        env_key = f"{prefix}{key}".upper()
        if isinstance(value, Mapping):
            _merge_secret_mapping(value, prefix=f"{env_key}_")
            continue
        if value is None:
            continue
        os.environ.setdefault(env_key, str(value))


def _load_secret_files() -> None:
    """Load secrets from standard .streamlit/secrets.toml locations if present."""
    candidate_paths: list[Path] = []

    explicit = os.getenv("STREAMLIT_SECRETS_PATH")
    if explicit:
        candidate_paths.append(Path(explicit).expanduser())

    candidate_paths.extend(
        [
            Path.home() / ".streamlit" / "secrets.toml",
            Path(__file__).resolve().parent.parent / ".streamlit" / "secrets.toml",
        ]
    )

    for path in candidate_paths:
        try:
            with path.open("rb") as fh:
                data = tomllib.load(fh)
        except FileNotFoundError:
            continue
        except Exception:
            continue

        if isinstance(data, Mapping):
            _merge_secret_mapping(data)


_load_secret_files()

"""Optional user settings from ``~/.config/review/config.toml``.

Example file::

    cache_dir = "~/.cache/review"

    [notebook]
    with = ["cartopy", "xarray"]   # extra packages for every notebook run
"""

from __future__ import annotations

import os
import tomllib
from pathlib import Path
from typing import Any

DEFAULT_CONFIG_PATH = Path("~/.config/review/config.toml")
DEFAULT_CACHE_DIR = Path("~/.cache/review")


def read_config(path: Path | None = None) -> dict[str, Any]:
    """Read the settings file, or return no settings if it does not exist.

    Parameters
    ----------
    path : Path, optional
        Settings file to read. Defaults to ``$REVIEW_CONFIG`` or
        ``~/.config/review/config.toml``.

    Returns
    -------
    dict[str, Any]
        The parsed settings (empty if the file is absent).
    """
    if path is None:
        path = Path(os.environ.get("REVIEW_CONFIG", DEFAULT_CONFIG_PATH))
    path = path.expanduser()
    if not path.is_file():
        return {}
    with path.open("rb") as handle:
        return tomllib.load(handle)


def resolve_cache_dir(config: dict[str, Any]) -> Path:
    """Return the folder where tools keep their downloads and outputs.

    Parameters
    ----------
    config : dict[str, Any]
        Settings as returned by :func:`read_config`.

    Returns
    -------
    Path
        The expanded cache folder.
    """
    return Path(config.get("cache_dir", DEFAULT_CACHE_DIR)).expanduser()

"""Command-line helpers for reviewing pull requests."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("review-tools-cli")
except PackageNotFoundError:  # pragma: no cover - only when not installed
    __version__ = "0.0.0"

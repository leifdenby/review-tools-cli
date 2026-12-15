"""Tests for the notebook tool's helpers (no network, no subprocesses)."""

import json
from pathlib import Path

from review_tools.config import read_config, resolve_cache_dir
from review_tools.github import PullRequest
from review_tools.notebook import (
    build_output_dir,
    build_package_list,
    build_uv_command,
    format_code_cells,
    parse_progress_line,
    select_notebooks,
)

PR = PullRequest(
    repo="example-org/example-repo",
    number=58,
    head_repo="someone/example-repo",
    head_sha="0123456789abcdef0123456789abcdef01234567",
    title="Example",
)


def test_select_notebooks_filters_by_extension_and_path() -> None:
    """Only .ipynb files are kept, optionally filtered by substring."""
    paths = ["docs/a.ipynb", "src/x.py", "docs/b.ipynb", "CHANGELOG.md"]
    assert select_notebooks(paths, None) == ["docs/a.ipynb", "docs/b.ipynb"]
    assert select_notebooks(paths, "b.ip") == ["docs/b.ipynb"]
    assert select_notebooks(paths, "nothing") == []


def test_build_package_list_installs_head_commit() -> None:
    """The PR head commit of the head repository is installed, plus extras."""
    packages = build_package_list(PR, ["xarray"], install_repo=True, html=False)
    assert f"git+https://github.com/someone/example-repo@{PR.head_sha}" in packages
    assert "jupyterlab" in packages
    assert packages[-1] == "xarray"
    assert "nbconvert" not in packages


def test_build_package_list_options() -> None:
    """--no-package drops the repository; --html adds nbconvert."""
    packages = build_package_list(PR, [], install_repo=False, html=True)
    assert not any(p.startswith("git+") for p in packages)
    assert "nbconvert" in packages


def test_build_uv_command() -> None:
    """Every package becomes a --with and the command comes last."""
    command = build_uv_command(["a", "b"], ["python", "x.py"], "3.12")
    assert command == [
        "uv", "run", "--no-project", "--python", "3.12",
        "--with", "a", "--with", "b", "python", "x.py",
    ]  # fmt: skip


def test_build_output_dir(tmp_path: Path) -> None:
    """Outputs are grouped by repository, PR and head commit."""
    assert (
        build_output_dir(tmp_path, PR)
        == tmp_path / "example-org-example-repo-58" / "0123456789"
    )


def test_format_code_cells_skips_markdown() -> None:
    """Only code cells are shown, numbered."""
    notebook = {
        "cells": [
            {"cell_type": "markdown", "source": ["# Title"]},
            {"cell_type": "code", "source": ["import os\n", "print(1)\n"]},
            {"cell_type": "code", "source": "x = 2"},
        ]
    }
    text = format_code_cells(json.dumps(notebook).encode())
    assert "Title" not in text
    assert "── cell 1/2 ──\nimport os\nprint(1)" in text
    assert "── cell 2/2 ──\nx = 2" in text


def test_parse_progress_line() -> None:
    """Runner progress lines decode; other output is ignored."""
    assert parse_progress_line(
        '@@review-progress@@ {"event": "cell", "index": 1}\n'
    ) == {
        "event": "cell",
        "index": 1,
    }
    assert parse_progress_line("hello\n") is None


def test_read_config_missing_and_present(tmp_path: Path) -> None:
    """A missing file means no settings; a present one is parsed."""
    assert read_config(tmp_path / "absent.toml") == {}
    config_path = tmp_path / "config.toml"
    config_path.write_text('cache_dir = "/somewhere"\n[notebook]\nwith = ["xarray"]\n')
    config = read_config(config_path)
    assert config["notebook"]["with"] == ["xarray"]
    assert resolve_cache_dir(config) == Path("/somewhere")

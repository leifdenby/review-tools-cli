# review-tools-cli

A growing collection of command-line helpers for reviewing pull requests, available as subcommands of `review`.

Requires the [GitHub CLI](https://cli.github.com/) (`gh`, logged in) and [uv](https://docs.astral.sh/uv/).

## Install

```sh
uv tool install --editable /path/to/review-tools-cli
```

or run without installing: `uv run --project /path/to/review-tools-cli review ...`.

## Tools

### `review notebook <PR>`

Runs the Jupyter notebooks a PR adds or changes and opens them with their outputs. Useful when notebooks are committed without outputs, so GitHub only shows the code.

```sh
review notebook https://github.com/example-org/example-repo/pull/12
review notebook example-org/example-repo#12
review notebook 12                      # inside a clone of the repository
```

What it does:

1. Finds the changed `.ipynb` files with `gh` and downloads them from the PR's head commit (forks included).
2. Prints the code cells and asks before running them, since this runs the PR author's code on your machine. The environment is throwaway but not a sandbox. `-y/--yes` skips the question.
3. Executes each notebook in a temporary `uv` environment with the repository installed at the PR's head commit, plus JupyterLab and matplotlib. A status line shows the current step, the cell being run and the elapsed time.
4. Starts JupyterLab in that same environment with the executed notebooks open in your browser, so you can also edit and re-run cells. Stop it with Ctrl-C.

If a cell fails, the error is shown and the notebook still opens with the outputs up to that cell.

Options:

| Option | Effect |
| --- | --- |
| `--path TEXT` | only notebooks whose path contains `TEXT` |
| `--with PACKAGE` | extra package for the environment (repeatable) |
| `--no-package` | don't install the repository itself (e.g. it isn't a Python package) |
| `--python 3.12` | Python version for the environment |
| `--html` | write static HTML and open it instead of starting JupyterLab |
| `--no-execute` | skip running; show only outputs stored in the notebook |
| `--cell-timeout SECONDS` | per-cell timeout (default 600) |
| `-y`, `--yes` | don't ask before running |

Outputs go to `~/.cache/review/<owner>-<name>-<pr>/<sha>/`. The notebook runs from that folder, so notebooks that read files relative to their own location in the repository won't find them.

## Settings

Optional, in `~/.config/review/config.toml` (or the file named by `$REVIEW_CONFIG`):

```toml
cache_dir = "~/.cache/review"

[notebook]
with = ["xarray"]   # extra packages for every notebook run
```

## Development

```sh
uv run --group dev pytest
uv run --group dev pre-commit run --all-files
```

Add a tool as a module in `src/review_tools/` with `add_arguments(parser)` and `run(args, config) -> int`, and register it in `cli.py`. Shared helpers: `github.py` (PR lookup via `gh`), `status.py` (spinner), `config.py` (settings).

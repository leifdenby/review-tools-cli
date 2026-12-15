"""Execute a notebook cell by cell, reporting progress on stdout.

This script runs inside the throwaway ``uv`` environment, not in the CLI's
own environment, so it imports ``nbformat`` and ``nbclient`` from there.
Each progress line starts with ``PROGRESS_PREFIX`` followed by JSON.

Usage: ``python _nb_runner.py <input.ipynb> <output.ipynb> <timeout_seconds>``
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROGRESS_PREFIX = "@@review-progress@@ "


def report_progress(**fields: object) -> None:
    """Print one progress message for the parent process.

    Parameters
    ----------
    **fields : object
        JSON-serialisable fields of the message; ``event`` names its kind.

    Returns
    -------
    None
    """
    print(PROGRESS_PREFIX + json.dumps(fields), flush=True)


def run_notebook(input_path: Path, output_path: Path, timeout: int) -> int:
    """Execute every code cell and save the notebook with its outputs.

    Execution stops at the first failing cell; the notebook is saved with
    the outputs produced up to and including that cell.

    Parameters
    ----------
    input_path : Path
        Notebook to execute.
    output_path : Path
        Where to write the executed notebook.
    timeout : int
        Per-cell timeout in seconds.

    Returns
    -------
    int
        0 if all cells ran, 1 if a cell failed.
    """
    import nbformat
    from nbclient import NotebookClient
    from nbclient.exceptions import CellExecutionError

    nb = nbformat.read(input_path, as_version=4)
    # Use the kernel of this environment, whatever the notebook was saved with.
    nb.metadata["kernelspec"] = {
        "name": "python3",
        "display_name": "Python 3 (ipykernel)",
        "language": "python",
    }
    client = NotebookClient(
        nb,
        timeout=timeout,
        kernel_name="python3",
        resources={"metadata": {"path": str(input_path.parent)}},
    )
    code_cells = [i for i, cell in enumerate(nb.cells) if cell.cell_type == "code"]
    report_progress(event="start", total=len(code_cells))
    status = 0
    with client.setup_kernel():
        for position, index in enumerate(code_cells, start=1):
            report_progress(event="cell", index=position, total=len(code_cells))
            try:
                client.execute_cell(nb.cells[index], index)
            except CellExecutionError as err:
                report_progress(
                    event="error",
                    index=position,
                    total=len(code_cells),
                    message=str(err)[-2000:],
                )
                status = 1
                break
    nbformat.write(nb, output_path)
    report_progress(event="done", status=status)
    return status


if __name__ == "__main__":
    sys.exit(run_notebook(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3])))

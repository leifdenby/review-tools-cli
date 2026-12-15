"""A dependency-free one-line status spinner for long-running steps."""

from __future__ import annotations

import itertools
import sys
import threading
import time
from types import TracebackType
from typing import TextIO

FRAMES = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"


class Spinner:
    """Show a spinner, the current step and the elapsed time on one line.

    On a terminal the line is redrawn in place. When output is not a
    terminal (e.g. piped to a file), each new message is printed once.

    Parameters
    ----------
    message : str
        The initial status message.
    stream : TextIO, optional
        Where to draw the spinner, by default ``sys.stderr``.
    """

    def __init__(self, message: str, stream: TextIO | None = None) -> None:
        self._message = message
        self._stream = stream or sys.stderr
        self._is_tty = self._stream.isatty()
        self._start = time.monotonic()
        self._stop_event = threading.Event()
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._last_width = 0

    def __enter__(self) -> Spinner:
        self.start()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        if self._thread is not None:
            self.finish("Failed" if exc_type else self._message, ok=exc is None)

    def start(self) -> None:
        """Start drawing the spinner in a background thread.

        Returns
        -------
        None
        """
        if self._is_tty:
            self._thread = threading.Thread(target=self._spin, daemon=True)
            self._thread.start()
        else:
            self._stream.write(f"… {self._message}\n")
            self._stream.flush()

    def update(self, message: str) -> None:
        """Change the status message.

        Parameters
        ----------
        message : str
            The new status message.

        Returns
        -------
        None
        """
        with self._lock:
            changed = message != self._message
            self._message = message
        if changed and not self._is_tty:
            self._stream.write(f"… {message}\n")
            self._stream.flush()

    def finish(self, message: str, ok: bool = True) -> None:
        """Stop the spinner and leave a final status line.

        Parameters
        ----------
        message : str
            The final message to print.
        ok : bool, optional
            Whether to mark the line as a success (✓) or failure (✗).

        Returns
        -------
        None
        """
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join()
            self._thread = None
        mark = "✓" if ok else "✗"
        self._write_line(f"{mark} {message} ({self._format_elapsed()})")
        self._stream.write("\n")
        self._stream.flush()

    def _format_elapsed(self) -> str:
        """Format the time since the spinner started.

        Returns
        -------
        str
            Elapsed time as e.g. ``"7s"`` or ``"1m05s"``.
        """
        seconds = int(time.monotonic() - self._start)
        if seconds < 60:
            return f"{seconds}s"
        return f"{seconds // 60}m{seconds % 60:02d}s"

    def _write_line(self, text: str) -> None:
        """Overwrite the current terminal line with ``text``.

        Parameters
        ----------
        text : str
            The text to show.

        Returns
        -------
        None
        """
        if self._is_tty:
            padding = " " * max(0, self._last_width - len(text))
            self._stream.write(f"\r{text}{padding}")
            self._last_width = len(text)
        else:
            self._stream.write(text)
        self._stream.flush()

    def _spin(self) -> None:
        """Redraw the spinner until stopped.

        Returns
        -------
        None
        """
        for frame in itertools.cycle(FRAMES):
            if self._stop_event.is_set():
                return
            with self._lock:
                message = self._message
            self._write_line(f"{frame} {message} ({self._format_elapsed()})")
            self._stop_event.wait(0.1)

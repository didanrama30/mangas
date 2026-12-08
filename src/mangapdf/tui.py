"""Interactive terminal UI built with Textual. Works in macOS Terminal/iTerm2 and Windows Terminal."""

from __future__ import annotations

import os
import subprocess
import sys
import threading
from pathlib import Path

from textual import on, work
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, Footer, Header, Input, Label, ProgressBar, RichLog

from . import __version__
from .core import Cancelled, Job, ScrapeError, run


def default_output_dir() -> Path:
    downloads = Path.home() / "Downloads"
    return downloads if downloads.is_dir() else Path.cwd()


def open_in_file_manager(path: Path) -> None:
    """Open a folder (or reveal a file) in Finder / Explorer / the Linux file manager."""
    if sys.platform == "win32":
        if path.is_file():
            subprocess.Popen(["explorer", "/select,", str(path)])
        else:
            os.startfile(path)  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", "-R", str(path)] if path.is_file() else ["open", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path.parent if path.is_file() else path)])


class MangaPdfApp(App):
    TITLE = "MangaPDF"
    SUB_TITLE = f"web page images → PDF  ·  v{__version__}"

    CSS = """
    Screen { layout: vertical; }
    #form { height: auto; padding: 1 2 0 2; }
    .row { height: auto; margin-bottom: 1; }
    .row Label { width: 12; padding-top: 1; color: $text-muted; }
    .row Input { width: 1fr; }
    .small { width: 14; }
    .small-label { width: 12; padding-top: 1; padding-left: 2; color: $text-muted; }
    #buttons { height: auto; padding: 0 2; }
    #buttons Button { margin-right: 2; }
    #status { padding: 1 2 0 2; height: auto; }
    #progress { padding: 0 2; height: auto; }
    #progress Bar { width: 1fr; }
    #log { margin: 1 2; border: round $primary; height: 1fr; }
    """

    BINDINGS = [
        ("ctrl+d", "start", "Download"),
        ("escape", "cancel", "Cancel"),
        ("ctrl+o", "open_folder", "Open folder"),
        ("ctrl+l", "clear_log", "Clear log"),
        ("ctrl+q", "quit", "Quit"),
    ]

    def __init__(self, output_dir: Path | None = None, min_size: int = 200, workers: int = 8) -> None:
        super().__init__()
        self._mp_output_dir = Path(output_dir) if output_dir else default_output_dir()
        self._mp_min_size = min_size
        self._mp_workers = workers
        self._mp_cancel = threading.Event()
        self._mp_running = False
        self._mp_last_pdf: Path | None = None

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="form"):
            with Horizontal(classes="row"):
                yield Label("URL")
                yield Input(placeholder="https://example.com/chapter-1", id="url")
            with Horizontal(classes="row"):
                yield Label("File name")
                yield Input(placeholder="(auto from URL)", id="output")
            with Horizontal(classes="row"):
                yield Label("Save to")
                yield Input(str(self._mp_output_dir), id="dir")
            with Horizontal(classes="row"):
                yield Label("Min size")
                yield Input(str(self._mp_min_size), type="integer", id="min_size", classes="small")
                yield Label("Workers", classes="small-label")
                yield Input(str(self._mp_workers), type="integer", id="workers", classes="small")
        with Horizontal(id="buttons"):
            yield Button("Download", id="start", variant="primary")
            yield Button("Cancel", id="cancel", variant="error", disabled=True)
            yield Button("Open folder", id="open")
        yield Label("Paste a URL and press Enter.", id="status")
        yield ProgressBar(id="progress", show_eta=False)
        yield RichLog(id="log", wrap=True, markup=True)
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#url", Input).focus()

    # ---- helpers -------------------------------------------------------

    def _mp_int_value(self, widget_id: str, default: int) -> int:
        try:
            return int(self.query_one(widget_id, Input).value)
        except ValueError:
            return default

    def _mp_set_running(self, running: bool) -> None:
        self._mp_running = running
        self.query_one("#start", Button).disabled = running
        self.query_one("#cancel", Button).disabled = not running
        for wid in ("#url", "#output", "#dir", "#min_size", "#workers"):
            self.query_one(wid, Input).disabled = running

    def _mp_status(self, text: str) -> None:
        self.query_one("#status", Label).update(text)

    def _mp_log(self, text: str) -> None:
        style = "yellow" if text.startswith("[skip]") else ""
        safe = text.replace("[", r"\[")
        self.query_one("#log", RichLog).write(f"[{style}]{safe}[/]" if style else safe)

    def _mp_progress(self, done: int, total: int) -> None:
        self.query_one("#progress", ProgressBar).update(total=total, progress=done)
        self._mp_status(f"Downloading images: {done}/{total}")

    # ---- actions -------------------------------------------------------

    @on(Input.Submitted)
    def _submitted(self) -> None:
        self.action_start()

    @on(Button.Pressed, "#start")
    def _start_pressed(self) -> None:
        self.action_start()

    @on(Button.Pressed, "#cancel")
    def _cancel_pressed(self) -> None:
        self.action_cancel()

    @on(Button.Pressed, "#open")
    def _open_pressed(self) -> None:
        self.action_open_folder()

    def action_start(self) -> None:
        if self._mp_running:
            return
        url = self.query_one("#url", Input).value.strip()
        if not url:
            self._mp_status("[red]Please enter a URL first.[/]")
            self.query_one("#url", Input).focus()
            return
        job = Job(
            url=url,
            output=self.query_one("#output", Input).value.strip() or None,
            output_dir=Path(self.query_one("#dir", Input).value.strip() or ".").expanduser(),
            min_size=self._mp_int_value("#min_size", 200),
            workers=self._mp_int_value("#workers", 8),
        )
        self._mp_cancel.clear()
        self._mp_set_running(True)
        self.query_one("#progress", ProgressBar).update(total=None, progress=0)
        self._mp_status("Opening page ...")
        self._run_job(job)

    def action_cancel(self) -> None:
        if self._mp_running:
            self._mp_cancel.set()
            self._mp_status("Cancelling ...")

    def action_open_folder(self) -> None:
        target = self._mp_last_pdf or Path(self.query_one("#dir", Input).value.strip() or ".").expanduser()
        if not target.exists():
            self._mp_status(f"[red]Folder does not exist yet: {target}[/]")
            return
        try:
            open_in_file_manager(target)
        except OSError as e:
            self._mp_status(f"[red]Could not open folder: {e}[/]")

    def action_clear_log(self) -> None:
        self.query_one("#log", RichLog).clear()

    # ---- background work ----------------------------------------------

    @work(thread=True, exclusive=True)
    def _run_job(self, job: Job) -> None:
        call = self.call_from_thread
        try:
            out = run(
                job,
                log=lambda m: call(self._mp_log, m),
                progress=lambda d, t: call(self._mp_progress, d, t),
                cancel=self._mp_cancel,
            )
        except Cancelled:
            call(self._mp_status, "[yellow]Cancelled.[/]")
            call(self._mp_log, "Cancelled.")
        except ScrapeError as e:
            call(self._mp_status, f"[red]{e}[/]")
            call(self._mp_log, f"Error: {e}")
        except Exception as e:  # noqa: BLE001 - show unexpected errors instead of crashing the UI
            call(self._mp_status, f"[red]Unexpected error: {e}[/]")
            call(self._mp_log, f"Unexpected error: {e!r}")
        else:
            self._mp_last_pdf = out
            call(self._mp_status, f"[green]Done![/] Saved to {out}  (Ctrl+O to open)")
            call(self._mp_log, f"Done! Saved to: {out}")
        finally:
            call(self._mp_set_running, False)

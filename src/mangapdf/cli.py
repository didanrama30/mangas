"""Entry point. With a URL it runs as a plain command-line tool; without one it opens the TUI."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .core import Cancelled, Job, ScrapeError, run


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="mangapdf",
        description="Download every image on a web page and merge them into one PDF. "
        "Run without a URL to open the interactive TUI.",
    )
    p.add_argument("url", nargs="?", help="web page URL (omit to open the TUI)")
    p.add_argument("-o", "--output", help="output PDF file name")
    p.add_argument("-d", "--dir", type=Path, help="folder to save the PDF in (default: current folder)")
    p.add_argument(
        "--min-size",
        type=int,
        default=200,
        help="skip images whose width or height is below this many pixels, to drop icons and logos (default: 200)",
    )
    p.add_argument("-w", "--workers", type=int, default=8, help="number of parallel downloads (default: 8)")
    p.add_argument("--no-tui", action="store_true", help="ask for the URL on the command line instead of opening the TUI")
    p.add_argument("-V", "--version", action="version", version=f"%(prog)s {__version__}")
    return p


def run_cli(args: argparse.Namespace, url: str) -> None:
    state = {"on_progress_line": False}

    def progress(done: int, total: int) -> None:
        print(f"\r[{done}/{total}] downloading...", end="", flush=True)
        state["on_progress_line"] = done < total
        if done == total:
            print()

    def log(msg: str) -> None:
        # Start on a fresh line so messages don't collide with the progress counter
        if state["on_progress_line"]:
            print()
            state["on_progress_line"] = False
        print(msg)

    job = Job(url=url, output=args.output, output_dir=args.dir, min_size=args.min_size, workers=args.workers)
    try:
        out = run(job, log=log, progress=progress)
    except ScrapeError as e:
        sys.exit(str(e))
    except Cancelled:
        sys.exit("Cancelled.")
    print(f"\nDone! Saved to: {out}")


def main() -> None:
    args = build_parser().parse_args()
    try:
        if args.url:
            run_cli(args, args.url)
        elif args.no_tui:
            run_cli(args, input("Enter URL: "))
        else:
            from .tui import MangaPdfApp

            MangaPdfApp(
                output_dir=args.dir,
                min_size=args.min_size,
                workers=args.workers,
            ).run()
    except KeyboardInterrupt:
        sys.exit("\nCancelled.")


if __name__ == "__main__":
    main()

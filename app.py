"""Entry point for the PennyWise desktop application."""

from __future__ import annotations

import argparse
import ctypes
import sys
import tkinter as tk
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pennywise.application import PennyWiseApp
from pennywise.storage import StorageError


def enable_dpi_awareness() -> None:
    """Keep text crisp on high-DPI Windows displays."""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="PennyWise — Personal Expense Tracker & Budget Manager")
    parser.add_argument(
        "--data",
        metavar="FILE",
        help="path to the JSON data file (default: data/finance_data.json, or the PENNYWISE_DATA environment variable)",
    )
    parser.add_argument(
        "--empty",
        action="store_true",
        help="start with empty records when no data file exists (first launch otherwise loads sample data)",
    )
    args = parser.parse_args(argv)

    enable_dpi_awareness()
    root = tk.Tk()
    try:
        app = PennyWiseApp(root, data_file=args.data, seed_demo=not args.empty)
    except StorageError as exc:
        tk.messagebox.showerror("PennyWise — Data error", str(exc))
        root.destroy()
        return 1
    app.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())

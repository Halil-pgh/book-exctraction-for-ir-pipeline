"""Choosing the folder of lesson PDFs, and waiting until PDFs are in it."""

from __future__ import annotations

import os
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path


def has_display() -> bool:
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def choose_folder(ask: Callable[[str], str] = input) -> Path | None:
    """A folder dialog (zenity, else tkinter); without a screen, the path is asked in the terminal."""
    title = "Choose the folder of lesson PDFs"
    if has_display() and shutil.which("zenity"):
        done = subprocess.run(
            ["zenity", "--file-selection", "--directory", f"--title={title}"],
            capture_output=True,
            text=True,
            check=False,
        )
        chosen = done.stdout.strip()
        return Path(chosen) if done.returncode == 0 and chosen else None
    if has_display():
        try:
            import tkinter
            from tkinter import filedialog

            root = tkinter.Tk()
            root.withdraw()
            chosen = filedialog.askdirectory(title=title, mustexist=False)
            root.destroy()
            return Path(chosen) if chosen else None
        except Exception:  # no usable Tk: fall back to the terminal
            pass
    answer = ask(f"{title} (type a path): ").strip()
    return Path(answer).expanduser() if answer else None


def pdfs_in(folder: Path) -> list[Path]:
    return sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() == ".pdf")


def wait_for_pdfs(
    folder: Path,
    ask: Callable[[str], str] = input,
    say: Callable[[str], None] = print,
    interactive: bool = True,
) -> list[Path]:
    """Wait until the folder holds PDFs and the user says go; then the PDFs, by name."""
    folder.mkdir(parents=True, exist_ok=True)
    while True:
        found = pdfs_in(folder)
        if found:
            say(f"{len(found)} PDF(s) in {folder}:")
            for path in found:
                say(f"  - {path.name}")
            if not interactive:
                return found
            answer = ask("Enter to start, 'r' to refresh the list, 'q' to quit: ")
        else:
            if not interactive:
                raise SystemExit(f"No PDFs in {folder}.")
            say(f"No PDFs in {folder} yet. Put the lesson PDFs into this folder.")
            answer = ask("Press Enter when the PDFs are in ('q' quits): ")
        answer = answer.strip().lower()
        if answer == "q":
            raise SystemExit("Quit.")
        if found and answer == "":
            return pdfs_in(folder)

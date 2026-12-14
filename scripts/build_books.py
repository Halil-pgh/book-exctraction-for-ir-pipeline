"""Builds the two test books that are not one PDF on the web (sources.tsv url "build").

    B38  Operating Systems: Three Easy Pieces: the 40 free chapter PDFs joined into one, with one
         bookmark per chapter (so prepare cuts it by chapter).
    B41  Chess Fundamentals (Capablanca, Project Gutenberg #33870, public domain): the Gutenberg
         HTML with its diagrams printed to PDF by headless Chrome, with the document outline.

Usage (from the project root): .venv/bin/python -I scripts/build_books.py [B38] [B41]
A book whose PDF is already in books/pdf/ is skipped.
"""

import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

from pypdf import PdfReader, PdfWriter

ROOT = Path(__file__).resolve().parent.parent
PDF = ROOT / "books" / "pdf"

OSTEP_URL = "https://pages.cs.wisc.edu/~remzi/OSTEP/"
OSTEP_FILE = "B38_arpaci-dusseau-ostep.pdf"
# (chapter number, file, title) in book order, from the book's index page. The dialogues, the
# summaries and the appendices are left out: they hold no new concepts.
OSTEP_CHAPTERS = [
    (2, "intro.pdf", "Introduction"),
    (4, "cpu-intro.pdf", "Processes"),
    (5, "cpu-api.pdf", "Process API"),
    (6, "cpu-mechanisms.pdf", "Direct Execution"),
    (7, "cpu-sched.pdf", "CPU Scheduling"),
    (8, "cpu-sched-mlfq.pdf", "Multi-level Feedback"),
    (9, "cpu-sched-lottery.pdf", "Lottery Scheduling"),
    (10, "cpu-sched-multi.pdf", "Multi-CPU Scheduling"),
    (13, "vm-intro.pdf", "Address Spaces"),
    (14, "vm-api.pdf", "Memory API"),
    (15, "vm-mechanism.pdf", "Address Translation"),
    (16, "vm-segmentation.pdf", "Segmentation"),
    (17, "vm-freespace.pdf", "Free Space Management"),
    (18, "vm-paging.pdf", "Introduction to Paging"),
    (19, "vm-tlbs.pdf", "Translation Lookaside Buffers"),
    (20, "vm-smalltables.pdf", "Advanced Page Tables"),
    (21, "vm-beyondphys.pdf", "Swapping: Mechanisms"),
    (22, "vm-beyondphys-policy.pdf", "Swapping: Policies"),
    (23, "vm-complete.pdf", "Complete VM Systems"),
    (26, "threads-intro.pdf", "Concurrency and Threads"),
    (27, "threads-api.pdf", "Thread API"),
    (28, "threads-locks.pdf", "Locks"),
    (29, "threads-locks-usage.pdf", "Locked Data Structures"),
    (30, "threads-cv.pdf", "Condition Variables"),
    (31, "threads-sema.pdf", "Semaphores"),
    (32, "threads-bugs.pdf", "Concurrency Bugs"),
    (33, "threads-events.pdf", "Event-based Concurrency"),
    (36, "file-devices.pdf", "I/O Devices"),
    (37, "file-disks.pdf", "Hard Disk Drives"),
    (38, "file-raid.pdf", "Redundant Disk Arrays (RAID)"),
    (39, "file-intro.pdf", "Files and Directories"),
    (40, "file-implementation.pdf", "File System Implementation"),
    (41, "file-ffs.pdf", "Fast File System (FFS)"),
    (42, "file-journaling.pdf", "FSCK and Journaling"),
    (43, "file-lfs.pdf", "Log-structured File System (LFS)"),
    (44, "file-ssd.pdf", "Flash-based SSDs"),
    (45, "file-integrity.pdf", "Data Integrity and Protection"),
    (48, "dist-intro.pdf", "Distributed Systems"),
    (49, "dist-nfs.pdf", "Network File System (NFS)"),
    (50, "dist-afs.pdf", "Andrew File System (AFS)"),
]

CHESS_URL = "https://www.gutenberg.org/cache/epub/33870/pg33870-images.html"
CHESS_FILE = "B41_capablanca-chess-fundamentals.pdf"


def fetch(url: str, target: Path) -> None:
    with urllib.request.urlopen(url, timeout=300) as answer, target.open("wb") as out:
        shutil.copyfileobj(answer, out)
    if target.read_bytes()[:5] != b"%PDF-":
        raise SystemExit(f"not a PDF: {url}")


def build_ostep() -> None:
    target = PDF / OSTEP_FILE
    writer = PdfWriter()
    with tempfile.TemporaryDirectory() as folder:
        for number, name, title in OSTEP_CHAPTERS:
            part = Path(folder) / name
            fetch(OSTEP_URL + name, part)
            first = len(writer.pages)
            for page in PdfReader(part).pages:
                writer.add_page(page)
            writer.add_outline_item(f"{number} {title}", first)
            print(f"  {number:>2} {title}: {len(writer.pages) - first} pages")
    writer.add_metadata({"/Title": "Operating Systems: Three Easy Pieces",
                         "/Author": "Remzi H. Arpaci-Dusseau, Andrea C. Arpaci-Dusseau"})
    with target.open("wb") as out:
        writer.write(out)
    print(f"B38 built: {target.relative_to(ROOT)} ({len(writer.pages)} pages)")


def build_chess() -> None:
    target = PDF / CHESS_FILE
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        raise SystemExit("B41 needs google-chrome or chromium to print the Gutenberg HTML to PDF")
    with tempfile.TemporaryDirectory() as profile:
        printed = Path(profile) / "chess.pdf"
        # (--blink-settings=scriptEnabled=false would stop Chrome from printing at all)
        subprocess.run([chrome, "--headless=new", "--disable-gpu", f"--user-data-dir={profile}",
                        "--no-pdf-header-footer", "--generate-pdf-document-outline",
                        f"--print-to-pdf={printed}", CHESS_URL],
                       check=True, capture_output=True, timeout=600)  # fmt: skip
        if not printed.exists():
            raise SystemExit("B41: Chrome wrote no PDF")
        reader = PdfReader(printed)
        writer = PdfWriter(clone_from=reader)
        writer.add_metadata({"/Title": "Chess Fundamentals", "/Author": "José Raúl Capablanca"})
        with target.open("wb") as out:
            writer.write(out)
    print(f"B41 built: {target.relative_to(ROOT)} ({len(reader.pages)} pages)")


BUILDERS = {"B38": (OSTEP_FILE, build_ostep), "B41": (CHESS_FILE, build_chess)}

if __name__ == "__main__":
    PDF.mkdir(parents=True, exist_ok=True)
    for code in sys.argv[1:] or list(BUILDERS):
        file, build = BUILDERS[code]
        if (PDF / file).is_file() and (PDF / file).stat().st_size > 0:
            print(f"{code} already there")
            continue
        build()

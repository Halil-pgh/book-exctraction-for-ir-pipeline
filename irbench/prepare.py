"""Step prepare: the PDFs of the chosen folder -> books.csv, page texts and chunks.csv."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable
from pathlib import Path

from irbench import chunking, pdftext
from irbench.store import Study, read_jsonl, write_jsonl

MIN_CHARS_PER_PAGE = 200  # below this on average, the PDF has no text layer (a scan)
_BAD_TITLES = re.compile(r"(^untitled$|\.(dvi|tex|pdf|indd|docx?)$|^microsoft word)", re.IGNORECASE)


def book_id(pdf: Path) -> str:
    digest = hashlib.sha256()
    with pdf.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()[:12]


def _title(info: dict[str, str], pdf: Path) -> str:
    title = info.get("Title", "").strip()
    if title and not _BAD_TITLES.search(title):
        return title
    return pdf.stem.replace("_", " ").replace("-", " ").strip()


def page_texts(study: Study, bid: str) -> list[str]:
    rows = read_jsonl(study.path("text", f"{bid}.jsonl"))
    return [row["text"] for row in sorted(rows, key=lambda r: r["page_no"])]


def prepare(study: Study, pdfs: list[Path], say: Callable[[str], None] = print) -> None:
    books = {row["book_id"]: row for row in study.table("books").read()}
    chunks_table = study.table("chunks")
    chunked = {row["book_id"] for row in chunks_table.read()}
    max_chars = int(study.settings.get("generator.max_chunk_chars", 60000))
    for pdf in pdfs:
        if pdf.read_bytes()[:5] != b"%PDF-":
            study.error("prepare", pdf.name, "not a PDF", str(pdf))
            say(f"  skipped (not a PDF): {pdf.name}")
            continue
        bid = book_id(pdf)
        if bid in books and bid in chunked:
            say(f"  already prepared: {pdf.name}")
            continue
        info = pdftext.pdf_info(pdf)
        try:
            pages = pdftext.extract_pages(pdf)
        except pdftext.PdfError as exc:
            study.error("prepare", bid, "text extraction failed", str(exc))
            say(f"  error: {pdf.name}: {exc}")
            continue
        cleaned = pdftext.clean_pages(pages)
        total = sum(len(p) for p in cleaned)
        has_text = bool(pages) and total / max(1, len(pages)) >= MIN_CHARS_PER_PAGE
        write_jsonl(
            study.path("text", f"{bid}.jsonl"),
            ({"book_id": bid, "page_no": i + 1, "text": t, "is_empty": not t.strip()}
             for i, t in enumerate(cleaned)),
        )  # fmt: skip
        row = {
            "book_id": bid,
            "title": _title(info, pdf),
            "author": info.get("Author", "").strip(),
            "year": "",
            "pages": len(pages),
            "language": "en",
            "source_path": str(pdf.resolve()),
            "license_note": "",
            "has_text": has_text,
        }
        if bid not in books:
            study.table("books").append([row])
            books[bid] = row
        if not has_text:
            study.error("prepare", bid, "no text layer (scanned PDF?)", pdf.name)
            say(f"  skipped (no text; needs OCR): {pdf.name}")
            continue
        chunks = make_chunks(pdf, cleaned, max_chars)
        rows = []
        for n, chunk in enumerate(chunks, start=1):
            text = chunking.chunk_text(cleaned, chunk.start, chunk.end)
            skipped, reason = chunk.skipped, chunk.reason
            if not skipped and len(text) < chunking.MIN_CHARS:
                skipped, reason = True, "too little text"
            rows.append({
                "chunk_id": f"{bid[:6]}-c{n:04d}",
                "book_id": bid,
                "chapter_title": chunk.chapter,
                "section_title": chunk.title,
                "page_start": chunk.start,
                "page_end": chunk.end,
                "chars": len(text),
                "method": chunk.method,
                "skipped": skipped,
                "skip_reason": reason,
            })  # fmt: skip
        chunks_table.append(rows)
        used = sum(1 for r in rows if not r["skipped"])
        say(f"  {pdf.name}: {len(pages)} pages, {len(rows)} chunks ({used} used),"
            f" chunking: {chunks[0].method if chunks else '-'}")  # fmt: skip


def make_chunks(pdf: Path, cleaned: list[str], max_chars: int) -> list[chunking.Chunk]:
    entries = chunking.outline_entries(pdf)
    pages = len(cleaned)
    base = chunking.chunks_from_outline(entries, pages) if entries else chunking.chunks_by_window(pages)
    out: list[chunking.Chunk] = []
    for chunk in base:
        out.extend(chunking.split_by_chars(chunk, cleaned, max_chars))
    return out

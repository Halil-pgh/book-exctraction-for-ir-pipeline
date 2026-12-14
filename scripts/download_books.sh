#!/usr/bin/env bash
# Downloads the books listed in books/sources.tsv into books/pdf/ (skips files already there),
# then rebuilds books/books.csv. Run from the project root: bash scripts/download_books.sh
# Web-only books (B22, B29) are not in sources.tsv; they were saved by hand under books/web/.
# Books whose url is "build" (B38, B41) are made by scripts/build_books.py (needs the venv).
set -u
cd "$(dirname "$0")/.."
mkdir -p books/pdf
tail -n +2 books/sources.tsv | while IFS=$'\t' read -r code file url; do
  if [ -s "books/pdf/$file" ]; then echo "$code already there"; continue; fi
  if [ "$url" = "-" ]; then echo "$code must be downloaded by hand: books/pdf/$file"; continue; fi
  if [ "$url" = "build" ]; then continue; fi
  curl -sSL -m 600 --retry 2 -o "books/pdf/$file" -w "$code %{http_code} %{size_download}B\n" "$url" || echo "$code ERROR"
  # a page instead of a PDF (login, form, block) is removed so it is not mistaken for the book
  if [ -e "books/pdf/$file" ] && [ "$(head -c 5 "books/pdf/$file")" != "%PDF-" ]; then
    rm -f "books/pdf/$file"; echo "$code is not a PDF, removed: download it by hand"
  fi
done
env -u PYTHONPATH .venv/bin/python -I scripts/build_books.py
python3 -I scripts/books_csv.py .

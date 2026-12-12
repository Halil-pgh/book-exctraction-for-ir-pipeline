"""books/books.csv: one row per book of book_list_decisions.md, with what was downloaded.

Usage: python3 scripts/books_csv.py <project root>
"""
import csv, hashlib, pathlib, re, subprocess, sys

root = pathlib.Path(sys.argv[1])
md = (root / "book_list_decisions.md").read_text(encoding="utf-8")
rows = [l for l in md.splitlines() if re.match(r"^\| B\d\d \|", l)]
books = {}
for l in rows:
    c = [x.strip() for x in l.strip("|").split("|")]
    books[c[0]] = {"title": c[1], "author": c[2], "topics": c[3], "access": c[4], "license_note": c[5], "link": c[6]}

src = {}
with open(root / "books/sources.tsv", encoding="utf-8") as f:
    for r in csv.DictReader(f, delimiter="\t"):
        src[r["code"]] = r

web = {"B22": "books/web/B22_berkeley-numerical-methods", "B29": "books/web/B29_pomax-primer-on-bezier-curves.html"}
out = []
for code, b in books.items():
    row = {"code": code, "book_id": "", "title": b["title"], "author": b["author"], "year": "",
           "pages": "", "language": "en", "source_path": "", "format": "", "download_url": "",
           "status": "missing", "license_note": b["license_note"], "topic_nos": b["topics"]}
    if code in src:
        p = root / "books/pdf" / src[code]["file"]
        row["download_url"] = "" if src[code]["url"] == "-" else src[code]["url"]
        if p.exists() and p.open("rb").read(5) == b"%PDF-":
            row["book_id"] = hashlib.sha256(p.read_bytes()).hexdigest()[:12]
            info = subprocess.run(["pdfinfo", str(p)], capture_output=True, text=True).stdout
            m = re.search(r"^Pages:\s+(\d+)", info, re.M)
            row["pages"] = m.group(1) if m else ""
            row["source_path"] = str(p.relative_to(root)); row["format"] = "pdf"; row["status"] = "downloaded"
    elif code in web and (root / web[code]).exists():
        p = root / web[code]
        files = sorted(p.glob("*.html")) if p.is_dir() else [p]
        h = hashlib.sha256(b"".join(x.read_bytes() for x in files)).hexdigest()
        row.update(book_id=h[:12], source_path=web[code], format="html", status="downloaded (web, relevant pages)")
    out.append(row)

with open(root / "books/books.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
    w.writeheader(); w.writerows(out)
for r in out:
    print(r["code"], r["status"], r["pages"], r["book_id"])

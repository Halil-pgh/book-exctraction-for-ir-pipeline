# irbench

irbench turns textbook PDFs into "I didn't understand the lesson" prompts. It measures an image
generator (today: irpipe) with them and writes a coverage report.

How it works, in full: `ARCHITECTURE.md`. The test books and the 165 scope topics:
`book_list_decisions.md`.

## Install

```bash
python3 -m venv .venv
env -u PYTHONPATH .venv/bin/pip install -e '.[dev]'
export OPENROUTER_API_KEY=...        # for the judge and the second-family checks
```

- The `claude` command must be installed and logged in (`claude -p` uses the subscription).
- `pdftotext`, `pdfinfo` and `pdftoppm` (poppler) are needed.
- On the first run the embedding model (BAAI/bge-small-en-v1.5) is downloaded to `.cache/fastembed/`.
- Run commands with `./irbench.sh`. It clears `PYTHONPATH`, so packages on it (such as ROS's) do
  not shadow the venv's.

## Start

```bash
./irbench.sh start
```

1. A folder dialog opens. Choose the folder of lesson PDFs.
2. If the folder has no PDFs, the tool waits. Put the PDFs in and press Enter.
3. It asks for the maximum number of concepts. Empty = no limit.
4. Every step runs in order. Before the pipeline run, it shows the number of jobs and asks.

Flags: `--folder`, `--name`, `--max-concepts N`, `--model`, `--aspect 9:16,16:9`, `--repeats N`,
`--stop-after <step>`, `--yes` (ask nothing).

The study is written to `studies/<name>/`. If it stops, the same command resumes where it stopped.

## Steps

| Step | What it does | Who |
|---|---|---|
| `prepare` | PDFs → `books.csv`, page texts, `chunks.csv` | local |
| `generate` | concepts per chunk, L1/L2/L3, hidden reference | `claude -p` (Sonnet) |
| `dedup` | removes duplicates → `concepts.csv`, `duplicates.csv` | embeddings + `claude -p` (Haiku) |
| `names` | joins the chapter/section names of different books | embeddings + `claude -p` (Haiku) |
| `select` | the limit, L3 numbers checked on page images, scope numbers → `prompts.csv`, `references.jsonl` | `claude -p` |
| `fact-check` | the references' facts checked by another family → `fact_check.csv` | OpenRouter (Qwen) |
| `probe` | similarity to Claude's default answer | `claude -p` (Haiku) |
| `bias` | a second reference for 100 concepts → `references_second.jsonl` | OpenRouter (Qwen) |
| `run` | `irpipe lesson "<prompt>" --frames 1 --aspect A --lang en` → `images.csv`, `data/` | irpipe |
| `evaluate` | programmatic checks + the judge → `scores.csv` | OpenRouter (Qwen3-VL) |
| `validate-judge` | perturbed images, mismatched pairs, repeats → `judge_validation.csv` | OpenRouter |
| `report` | `report/index.html`, galleries, `report/review.html` | local |

Run one step again: `./irbench.sh <step> --study <name>`. Status: `./irbench.sh status --study <name>`.

Other commands:

- `./irbench.sh select --study <name> --max-concepts 500` (or `--all`): changes the selection.
- `./irbench.sh run --study <name> --retry-failed`: also runs again the jobs that failed in the pipeline.
- `./irbench.sh compare --study <name> --a <run_id> --b <run_id>`: compares two pipeline versions side by side with the judge.
- `./irbench.sh add-human --study <name> verdicts.csv`: adds the verdicts downloaded from the review page.
- `./irbench.sh add-field "New Field"`: adds a field proposed in the report to the taxonomy.

## Reviewing the images one by one

Open `studies/<name>/report/review.html` in a browser. Type your name. For each image press `p`
(pass), `f` (fail) or `u` (unsure). When done, "Download CSV", then `add-human`. The report shows
agreement with the judge and between the two reviewers (Cohen's kappa).

## Settings

`irbench.toml`: models, thresholds, parallel jobs, the irpipe folder. A study's own settings are in
`studies/<name>/settings.json` and override `irbench.toml`.

## Cautions

- Generation and the pipeline run use the same `claude -p` subscription. Do not run them at the
  same time. Two irbench processes cannot work on the same study (lock file).
- When a limit is reached, the step stops. Run the same command later. Runs that failed for a
  limit are tried again.
- irpipe is never changed. Only its command line is called. Its intermediate outputs are deleted;
  only the final image is kept.
- The OpenRouter key is read only from the environment. Never write it into a file.

## Test books

`bash scripts/download_books.sh` downloads the test books listed in `books/sources.tsv` to
`books/pdf/` and rebuilds `books/books.csv`. Five books must be downloaded by hand (B05, B06, B07,
B19, B35); their file names are in `books/sources.tsv`.

The trial study `studies/trial` (2 books, 2 concepts, 6 real irpipe runs) shows what a finished
study looks like: open `studies/trial/report/index.html`.

## Tests

```bash
env -u PYTHONPATH .venv/bin/python -m pytest
```

The tests run the whole chain with a fake `claude`, a fake irpipe and a fake OpenRouter server.
They make no real calls.

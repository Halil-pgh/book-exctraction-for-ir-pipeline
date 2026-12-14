# irbench

irbench turns textbook PDFs into "I didn't understand the lesson" prompts. It measures an image
generator (today: irpipe) with them and writes a coverage report.

How it works, in full: `ARCHITECTURE.md`. The test books and the 165 scope topics:
`book_list_decisions.md`.

## Install

What must be on the computer:

| What | Why | How to check |
|---|---|---|
| Python 3.12 or newer | irbench itself | `python3 --version` |
| poppler (`pdftotext`, `pdfinfo`, `pdftoppm`) | reading the PDFs | `pdftotext -v` |
| `claude`, logged in | generation, dedup, probe; irpipe uses it too | `claude -p "hi"` answers |
| `codex`, logged in (optional) | writes half of the concepts | `codex login`, then `codex exec "hi"` answers |
| irpipe in `../IR-image-pipeline-1.0` | the measured pipeline | `../IR-image-pipeline-1.0/.venv/bin/irpipe --help` |
| `OPENROUTER_API_KEY` (optional) | the judge, fact-check, second reference | `echo ${OPENROUTER_API_KEY:+set}` |
| Google Chrome or Chromium (optional) | only to build the chess book B41 | `google-chrome --version` |

```bash
python3 -m venv .venv
env -u PYTHONPATH .venv/bin/pip install -e '.[dev]'
(cd ../IR-image-pipeline-1.0 && make venv)   # irpipe, once (see its README)
export OPENROUTER_API_KEY=...                # in each new terminal; never write it into a file
```

- Without `codex` (not installed or not logged in), Claude writes every concept; nothing else
  needs to change.
- Without `OPENROUTER_API_KEY`, the four judge steps (fact-check, bias, evaluate,
  validate-judge) are skipped; everything else runs. You can run them later (step 5 below).
- irpipe somewhere else: change `[irpipe] folder` in `irbench.toml`.
- On the first run the embedding model (BAAI/bge-small-en-v1.5) is downloaded to `.cache/fastembed/`.
- Run commands with `./irbench.sh`. It clears `PYTHONPATH`, so packages on it (such as ROS's) do
  not shadow the venv's.

## Do everything yourself, step by step

**1. Get the books** (all test books, about 1.3 GB; the big test uses about 600 MB of them):

```bash
bash scripts/download_books.sh
```

**2. A quick test** (about 10 minutes; 13 sections, 4 concepts, 12 pipeline runs):

```bash
./irbench.sh start --folder books/big-test --name quick-test \
    --sample-chunks 13 --max-concepts 4 --aspect 16:9 --run-jobs 6 --yes
```

`--sample-chunks 13` writes concepts from only 13 sections (one per book) instead of all 1306.

**3. Look at the results** in `studies/quick-test/`:

- `report/index.html`: the report (summary, coverage, breakdowns, galleries with every prompt,
  image and hidden answer key).
- `report/review.html`: the images one by one, for your own pass/fail (section "Reviewing").
- `concepts.csv` and `prompts.csv`: every concept and prompt, with the model that wrote it.
- `errors.csv`: what failed and why. `./irbench.sh status --study quick-test`: what is done.

**4. Review the images yourselves**: see "Reviewing the images one by one" below.

**5. If the judge steps were skipped** (no key at the time), set the key and run them:

```bash
export OPENROUTER_API_KEY=...
for step in fact-check bias evaluate validate-judge report; do ./irbench.sh $step --study quick-test; done
```

**6. The big test** (all 1306 sections of the 13 books):

```bash
./irbench.sh start --folder books/big-test --name big-test --max-concepts 200 --run-jobs 6
```

- Writing the concepts: about 650 Claude and 650 Codex calls, roughly 3–4 hours.
- Each selected concept is 6 pipeline runs (L1, L2, L3 × 9:16 and 16:9). In the quick test a run
  took about 2 minutes, so 200 concepts = 1200 runs, about 7 hours with 6 at once.
  `--aspect 16:9` halves it.
- Before the pipeline run it shows the number of jobs and asks. If a limit stops it, run the
  same command later: it resumes where it stopped.
- The field list has no Operating Systems, Computer Networks or cell biology field; in the quick
  test 29% of the concepts went to "Other" for that reason. To give them their own field, add it
  before the big test: `./irbench.sh add-field "Operating Systems"`.

## Start

```bash
./irbench.sh start
```

1. A folder dialog opens. Choose the folder of lesson PDFs.
2. If the folder has no PDFs, the tool waits. Put the PDFs in and press Enter.
3. It asks for the maximum number of concepts. Empty = no limit.
4. Every step runs in order. Before the pipeline run, it shows the number of jobs and asks.

Flags: `--folder`, `--name`, `--max-concepts N`, `--model`, `--backend claude|codex|split`,
`--codex-share 0.5`, `--aspect 9:16,16:9`, `--repeats N`, `--run-jobs N` (pipeline runs at
once), `--sample-chunks N` (quick study: only N sections, one per book), `--stop-after <step>`,
`--yes` (ask nothing).

The study is written to `studies/<name>/`. If it stops, the same command resumes where it stopped.

## Steps

| Step | What it does | Who |
|---|---|---|
| `prepare` | PDFs → `books.csv`, page texts, `chunks.csv` | local |
| `generate` | concepts per chunk, L1/L2/L3, hidden reference | `claude -p` (Sonnet) and `codex exec` (gpt-6.2-sol), split by chunk |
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
- Splitting the generation between Claude and Codex (`generator.backend = "split"`, the default)
  spares the Claude limit. If one of them hits its limit (or is not installed or not logged
  in), the other takes its chunks. `prompts.csv` (`generator_model`) and the report show which
  model wrote each prompt. `dedup` and the number check can move to Codex too: set
  `backend = "codex"` in their section. The pipeline run (irpipe) always uses Claude: Codex
  cannot take that part.
- When a limit is reached, the step stops. Run the same command later. Runs that failed for a
  limit are tried again.
- irpipe is never changed. Only its command line is called. Its intermediate outputs are deleted;
  only the final image is kept.
- The OpenRouter key is read only from the environment. Never write it into a file.

## Test books

`bash scripts/download_books.sh` downloads the test books listed in `books/sources.tsv` to
`books/pdf/`, builds B38 and B41 (`scripts/build_books.py`: OSTEP joined from its chapter PDFs,
the Gutenberg chess book printed to PDF with Chrome) and rebuilds `books/books.csv`. Five books
must be downloaded by hand (B05, B06, B07, B19, B35); their file names are in `books/sources.tsv`.

**The big test set** (`books/big-test/`, links into `books/pdf/`): 13 books the team can judge
itself: computer engineering (B09, B15, B16, B17, B25, B26, B36 to B39), high-school biology and
chemistry (B40, B31) and chess (B41). See `book_list_decisions.md` section 10. It gives 1306
chunks. How to run it: step 6 above.

`studies/` is not in git: every study stays on the computer that ran it. Share a study by
copying its folder.

## Tests

```bash
env -u PYTHONPATH .venv/bin/python -m pytest
```

The tests run the whole chain with a fake `claude`, a fake `codex`, a fake irpipe and a fake
OpenRouter server. They make no real calls.

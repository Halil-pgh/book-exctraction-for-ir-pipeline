# irbench architecture: how the benchmark works

This document describes the whole benchmark: what it measures, how every step works, which files
it writes, which models it uses and why it was built this way. It matches the code in `irbench/`
as of 13 December 2026. For day-to-day use, see `README.md`.

Contents

1. [What it is](#1-what-it-is)
2. [Decisions](#2-decisions)
3. [The big picture](#3-the-big-picture)
4. [Code layout](#4-code-layout)
5. [A study folder](#5-a-study-folder)
6. [The steps in detail](#6-the-steps-in-detail)
7. [Tables and identifiers](#7-tables-and-identifiers)
8. [Models, cost and time](#8-models-cost-and-time)
9. [Bias: the same model family on both sides](#9-bias-the-same-model-family-on-both-sides)
10. [Reliability: resuming, errors, limits](#10-reliability-resuming-errors-limits)
11. [Settings](#11-settings)
12. [Tests](#12-tests)
13. [Extending it](#13-extending-it)
14. [Known limits and open items](#14-known-limits-and-open-items)

---

## 1. What it is

irbench turns textbook PDFs into "I didn't understand the lesson" requests and measures an image
generator with them. The result is a coverage report: which STEM topics the generator can teach
with one picture, and which it cannot.

Key terms:

| Term | Meaning |
|---|---|
| **IR** | Intermediate representation (not infrared). |
| **irpipe** | The system measured today: `../IR-image-pipeline-1.0`. A closed box: a prompt goes in, a picture comes out. Its code is never changed or read; only its command line is called. |
| **Study** | One run of the benchmark on one folder of PDFs: `studies/<name>/`. |
| **Chunk** | One section of a book (about 8–15 pages). The unit of generation. |
| **Concept** | One idea that a single picture could teach (a law, a method, a theorem with its reason, a model). |
| **L1 / L2 / L3** | Three requests per concept, from short to detailed (section 6.2). |
| **Hidden reference** | The answer key of a concept. The judge sees it; the measured system never does. |
| **Run** | One pass of the measured system over the prompts, with one pipeline version: `run_id`. |
| **Judge** | A vision-language model (VLM) that scores each picture. |

The benchmark is **general**. The prompts contain nothing specific to irpipe (no "Manim", no
"frame", no colours, no aspect ratio). The same prompt set can measure another image generator,
and later the video pipeline, through a new adapter (section 13).

## 2. Decisions

Taken by the team on 12 December 2026.

| Topic | Decision |
|---|---|
| Goal | Measure which STEM topics with a mathematical core the pipeline covers. |
| Input | Any number of lesson PDFs in a folder the user picks at start. The 35 books in `book_list_decisions.md` are only for testing. |
| Prompt kind | A student's "I didn't understand" request, in English. |
| Levels | L1, L2 and L3 for every concept. |
| Generator | `claude -p` (the team's subscription). The model is a setting. |
| Generator, 14 Dec | Split between `claude -p` and `codex exec` (the team's ChatGPT subscription) to spare the Claude limit: each chunk goes to one of them by its id; a backend at its limit hands its chunks to the other (sections 6.2, 8). |
| Measured entry point | `irpipe lesson "<prompt>" --frames 1` |
| Aspect ratios | Both 9:16 and 16:9. |
| Language | English only (`--lang en`). |
| Intermediate outputs | Not used. Only the final picture is measured. |
| Judge (VLM) | Qwen3-VL-235B-A22B-Instruct through OpenRouter. |
| Number of prompts | Set by the books. An optional upper limit is asked at start. |
| Human set | Optional. |
| Bias measures | All of them accepted (section 9). |
| Dev/test split | **None.** Every concept is measured. The two team members check the images one by one. |
| Team | The same two people build the pipeline and the benchmark. |

## 3. The big picture

```mermaid
flowchart TD
    S[start<br/>pick a folder, wait for PDFs] --> P[prepare<br/>text, cleaning, chunks]
    P --> G[generate<br/>claude -p: concepts, L1/L2/L3, hidden reference]
    G --> D[dedup<br/>embeddings + claude -p]
    D --> N[names<br/>join chapter/section names]
    N --> SE[select<br/>limit, L3 numbers on page images, scope]
    SE --> FC[fact-check<br/>second model family]
    SE --> PR[probe<br/>similarity to Claude's default]
    SE --> B[bias<br/>second reference]
    SE --> R[run<br/>irpipe lesson, 9:16 and 16:9]
    R --> E[evaluate<br/>programmatic + VLM judge]
    B --> E
    E --> V[validate-judge<br/>perturbed images, mismatches, repeats]
    E --> RP[report<br/>coverage, galleries, review page]
    V --> RP
    FC --> RP
    PR --> RP
```

The steps run in this order (`irbench start` runs them all):

```
prepare → generate → dedup → names → select → fact-check → probe → bias → run → evaluate → validate-judge → report
```

Three kinds of work:

- **Local work:** reading PDFs, chunking, embeddings, image checks, the report. No network.
- **`claude -p` calls** (subscription): generation, dedup, names, L3 number check, scope mapping,
  probe. Claude is the same family as the measured pipeline, so nothing that *scores* the
  pipeline uses Claude.
- **`codex exec` calls** (the ChatGPT subscription, OpenAI models): by default half of the
  generation (`generator.backend = "split"`); dedup, names and the number check can be moved to
  it too (`<step>.backend = "codex"`). The probe always stays on Claude: it measures Claude's
  default.
- **OpenRouter calls** (pay per token, a second model family): fact-check, second reference,
  judge, judge validation, pairwise comparison.

Plus the **measured system** itself (irpipe), which uses the same `claude -p` subscription.

## 4. Code layout

```
book-exctraction/
├── irbench/                     the package
│   ├── cli.py                   commands, step order, the study lock
│   ├── config.py                settings (irbench.toml + a study's settings.json)
│   ├── store.py                 the study folder, CSV/JSONL tables, raw files
│   ├── picker.py                folder dialog, waiting for PDFs
│   ├── pdftext.py               pdftotext, cleaning, page images (pdftoppm)
│   ├── chunking.py              chunks from PDF bookmarks (or fixed windows)
│   ├── prepare.py               step prepare
│   ├── checks.py                rule checks on generated concepts
│   ├── generate.py              step generate
│   ├── embed.py                 local embeddings with a cache
│   ├── concepts.py              merges every step's results into the tables
│   ├── dedup.py                 step dedup
│   ├── naming.py                step names; scope mapping
│   ├── select.py                step select; L3 number check
│   ├── audit.py                 steps fact-check and bias
│   ├── probe.py                 step probe
│   ├── run.py                   step run
│   ├── adapters/base.py         the adapter interface
│   ├── adapters/irpipe.py       the irpipe adapter
│   ├── imagecheck.py            programmatic picture checks
│   ├── judge.py                 the VLM judge calls and the scoring rules
│   ├── evaluate.py              step evaluate
│   ├── validate.py              step validate-judge
│   ├── compare.py               command compare
│   ├── report.py                step report; human verdicts
│   ├── parallel.py              thread pool with progress and stop
│   ├── taxonomy.py              field list and scope list
│   └── llm/                     claude.py (claude -p), openrouter.py, clients.py, jsonx.py
├── system_prompts/generator_v1.md   the generator's system prompt
├── judge_prompts/                   blind_open, blind_choice, referenced, boxes, pairwise (v1)
├── irbench.toml                 settings
├── irbench.sh                   launcher (runs the venv's Python with PYTHONPATH cleared)
├── taxonomy.json                the field list, versioned
├── scope_list.json              the video project's 165 topics
├── book_list_decisions.md       the test books and the 165 topics
├── books/                       test books (books.csv, sources.tsv, pdf/, web/)
├── scripts/                     download_books.sh, books_csv.py
├── tests/                       unit and end-to-end tests
├── archive/tr/                  Turkish originals of earlier documents
└── studies/<name>/              one folder per study
```

Design rules of the code:

- Every step reads and writes only its study folder.
- Every model answer is saved as a raw file before anything is derived from it.
- Tables are rebuilt from raw files, so they always agree with each other.
- Standard library plus four packages: `pypdf`, `pillow`, `numpy`, `fastembed`. HTTP to OpenRouter
  uses `urllib`.

## 5. A study folder

```
studies/<name>/
├── settings.json            this study's settings (on top of irbench.toml)
├── .lock                    present while an irbench process works on the study
├── books.csv                one row per PDF
├── text/<book_id>.jsonl     page texts (page_no, text, is_empty)
├── chunks.csv               one row per chunk
├── rejected.csv             candidates that failed the checks, with reasons
├── duplicates.csv           candidates dropped as duplicates
├── name_mapping.csv         book titles → common topic/subtopic names
├── concepts.csv             every unique concept (selected or not)
├── selection.json           the limit, the seed and the selected concept_ids
├── prompts.csv              L1/L2/L3 of the selected concepts
├── references.jsonl         hidden references of the selected concepts (never sent to the pipeline)
├── references_second.jsonl  second references for the bias sample
├── fact_check.csv           fact-check disagreements
├── runs.csv                 one row per run_id
├── images.csv               one row per picture (or failed job)
├── scores.csv               one row per (picture, measure)
├── judge_validation.csv     one row per judge-validation trial
├── pairwise.csv             version comparison (optional)
├── human.csv                human verdicts from the review page (optional)
├── errors.csv               failed calls of any step
├── data/<concept_id>/<level>_<aspect>_<run_id>_<repeat>_<frame>.png
├── raw/                     raw answers of every step (see below)
└── report/                  index.html, gallery/<field>.html, review.html
```

`raw/` holds one JSON file per item, per step:

| Folder | One file per | Content |
|---|---|---|
| `raw/generate/` | chunk | the generator's candidates, cost, usage, model, prompt version |
| `raw/dedup/` | candidate | verdict (new/duplicate), similarity, reason, order |
| `raw/names/` | name group | how the model joined a group of titles |
| `raw/numbers/` | selected concept | L3 number check status and corrections |
| `raw/page_images/` | book | rendered PDF pages used by the number check |
| `raw/scope.json` | (one file) | concept_id → scope topic number |
| `raw/fact_check/` | selected concept | the second family's verdict on each statement |
| `raw/probe/` | batch of 10 L1s | Claude's "default" answers |
| `raw/probe_similarity/` | selected concept | similarity of that answer to L3 |
| `raw/bias/` | sampled concept | the second family's reference |
| `raw/run/` | pipeline job | status, files, seconds, exit code, cost, message |
| `raw/programmatic/` | picture | programmatic measures |
| `raw/judge/<image_id>/` | judge call | the judge's answer, model, prompt version, cost |
| `raw/perturbed/` | perturbed picture | the bent copies made by validate-judge |
| `raw/embeddings.npz` | (one file) | embedding cache (text hash → vector) |

## 6. The steps in detail

### 6.0 start

`irbench start` (code: `cli.cmd_start`, `picker.py`):

1. A folder dialog opens (zenity; else tkinter; without a screen the path is asked in the
   terminal). `--folder` skips the dialog.
2. If the folder has no PDFs, the tool waits. It lists the PDFs it finds; Enter starts.
3. It asks for the maximum number of concepts (empty = no limit). `--max-concepts N` skips the
   question.
4. It creates `studies/<name>/` (name = `--name`, else the folder's name) with `settings.json`.
   If the study exists, it resumes.
5. It warns when `OPENROUTER_API_KEY` is not set: the OpenRouter steps are then skipped.
6. It runs every step in order. Before `run`, it shows the number of pipeline jobs and a rough
   time, and asks for confirmation.

A study can be run step by step: `irbench <step> --study <name>`. Every step resumes.

### 6.1 prepare

Code: `prepare.py`, `pdftext.py`, `chunking.py`.

- **book_id** = the first 12 hex characters of the file's SHA-256. Renaming the file keeps the id.
- **Title and author** come from the PDF metadata. A missing or junk title (e.g. "Microsoft
  Word - ...") falls back to the file name. Nothing is invented.
- **Text** comes from `pdftotext -enc UTF-8` (reading order, no `-layout`), page by page.
- **Cleaning:** a short line that appears in the top or bottom 3 lines of at least 15% of the
  pages (and of at least 3 pages) is a running head or footer, such as "Access for free at
  openstax.org"; it is removed wherever it appears. Page numbers in the top or bottom 3 lines
  are removed. Words broken with a hyphen at a line end are joined.
- **Scans:** a PDF with under 200 characters per page on average has no text layer. It is
  recorded, logged and skipped (it would need OCR).
- **Chunking from bookmarks** (26 of the 28 test PDFs have them):
  - The bookmark depth is chosen per book: the shallowest depth whose page-weighted median
    section length is at most 15 pages. In most books this is the section level.
  - Bookmarks that start on the same page become one chunk (the last teaching title names it).
  - Non-teaching parts are skipped by their full title: exercises, review, summary, key terms,
    key equations, answers, index, references, preface, "Key Concepts and Summary",
    "Additional Exercises: ..." and similar. Titles like "Solutions and Colloids" are kept,
    because the whole title is matched, not one word.
  - A section longer than 25 pages is split into 12-page parts; a chunk longer than 60,000
    characters is split at page borders.
  - Chunks with less than 300 characters are skipped.
- **Without bookmarks** (B24, B25 in the test set): fixed 8-page windows. The printed table of
  contents is not parsed.
- The chunk text sent to the generator carries page marks: `[[p. 17]]`. The generator uses them
  to give source pages.

Output: `books.csv`, `text/<book_id>.jsonl`, `chunks.csv`.

Measured on the 28 test PDFs: 4050 chunks, 3249 used, median 7156 characters.

### 6.2 generate

Code: `generate.py`, `checks.py`, `system_prompts/generator_v1.md`.

One model call per usable chunk. Chunks are independent, so they run in parallel
(`generator.jobs` per backend, default 4). Who writes is `generator.backend`:

- `claude`: `claude -p` with `generator.model` (Sonnet).
- `codex`: `codex exec` with `codex.model` (gpt-6.2-sol, effort medium).
- `split` (default): each chunk goes to one of them, by a hash of its chunk id
  (`generator.codex_share` of the chunks to Codex, default 0.5). A rerun picks the same.

With `generator.fallback` (default true) a backend that hits its subscription limit, or cannot
be used at all (the command is not installed, or not logged in), hands the rest of its chunks
to the other one; so a machine without Codex simply writes everything with Claude. The step
stops only when neither can write. The raw file records `backend` and `model`; `concepts.csv`
(`model`) and `prompts.csv` (`generator_model`) carry it, and the report breaks the pass rate
down by it (section 6.12). Both get the same system prompt, input and JSON schema.
On a trial chunk (Think DSP, "Sounds and signals") Codex gave the same five concepts as Claude,
all passing the checks, in 70 s against Claude's ~35 s.

The input is:

1. The system prompt `generator_v1.md` (versioned).
2. Book title and author, chapter and section titles, page range.
3. The field list from `taxonomy.json`.
4. The chunk's clean text with page marks.

The answer must follow a JSON schema (`claude -p --json-schema`, `codex exec --output-schema`): at most 5 concepts, each with
these fields:

| Field | What |
|---|---|
| `field` | One field from the list, or `Other` with `field_proposal`. |
| `topic`, `subtopic` | The book's chapter and section titles, without numbers. |
| `concept` | Short name, 2–8 words, as it reads mid-sentence, no digits. |
| `L2` | The student's confusion, from what the section explains. 12–35 words, no digits. |
| `L3` | The section's concrete example with its own values. 35–100 words. No final answer. |
| `L3_source_pages` | 1–3 pages of that example. |
| `L3_missing_value` | True if a value of the example was lost in the extracted text. |
| `source_pages` | Pages where the concept is explained. |
| `main_idea` | The core idea in 1–2 sentences. |
| `expected_items_L2` | 2–4 items a good picture for L2 must show. |
| `expected_items_L3` | 3–6 items for L3, with the given values and the book's result. |
| `fact_checks` | 2–4 true statements a picture could get wrong. |
| `must_not_show` | 1–3 mistakes or misconceptions a picture must not show. |
| `blind_answer`, `blind_distractors` | The concept as a multiple-choice answer, and 3 plausible wrong options of the same field. |
| `is_static`, `expected_steps` | Can one still picture teach it? If not, its 2–6 steps (for video). |
| `reason` | Why this concept was chosen. |

**The three levels:**

| Level | What | Who writes it | Length |
|---|---|---|---|
| L1 | Only the concept's name: `I don't understand <concept>.` | A template. The model gives only the short name. | 4–12 words |
| L2 | The point that confuses the student, from the book's angle | The model, from the book | 12–35 words |
| L3 | The book's concrete example, with its own numbers | The model, from the book | 35–100 words |

L1 uses `concept`, not the section title: one section gives up to 5 concepts, and a section
title would make all their L1s the same sentence.

**A real example** from the trial study (Chasnov, *Mathematical Biology*, pages 13–19):

- L1: "I don't understand the Lotka-Volterra predator-prey model."
- L2: "I don't understand why predator and prey numbers keep cycling in this model, and why the
  predators peak after the prey instead of together."
- L3: "For the dimensionless system dU/dt = r(U − UV) and dV/dt = (UV − V)/r, with prey U and
  predators V, what do the time series and the predator-versus-prey curves look like for
  r = 0.5, 1 and 2, starting at V = 1 with U = 1.1 for the time series and U = 1.1, 1.2, …, 2.0
  for the predator-versus-prey curves?"

Its hidden reference (shortened):

```json
{
  "concept_id": "011356-c0001-5",
  "field": "Biology (Mathematical Models)",
  "topic": "Population Dynamics",
  "subtopic": "The Lotka-Volterra predator-prey model",
  "main_idea": "Prey grow on their own and are lost through encounters with predators, while predators die off on their own and multiply by eating prey. ...",
  "expected_items": {
    "L1": [],
    "L2": ["prey and predator oscillating periodically in time", "predator peaks coming after prey peaks", "..."],
    "L3": ["time series of U and V for r = 0.5, 1 and 2", "closed orbits around the point (1, 1) in the phase plane", "..."]
  },
  "fact_checks": ["The coexistence fixed point of the dimensionless system is (1, 1)", "..."],
  "must_not_show": ["prey and predator peaking at the same time", "..."],
  "blind_recognition": {"answer": "Predator-prey population cycles (Lotka-Volterra model)",
                        "distractors": ["Competition between two species for shared resources",
                                        "Logistic growth with a carrying capacity",
                                        "Damped oscillation of a spring-mass system"]},
  "is_static": false,
  "expected_steps": ["prey increase while predators are few", "..."],
  "source": {"book_id": "011356160e33", "chunk_id": "011356-c0001", "pages": "13-19", "L3_pages": "17-19"}
}
```

**Rules for the requests** (in the system prompt, and checked in code where possible):

1. English, in a student's voice.
2. One concept per request.
3. Each request stands alone: no "my book", "Example 4.1", "Figure 3.2", "the section".
4. No copying: L2/L3 must not share a run of 8 or more words with the chunk.
5. No picture or format orders: no "draw", "diagram", "colours", "animation", "aspect ratio".
6. Numbers only in L3.
7. Every detail of L2 and L3 comes from the book, not from the model's imagination.

**Checks** (`checks.check`; they stop broken rows, they are not a quality filter). A candidate is
rejected, with reasons in `rejected.csv`, when:

- a required field is empty or a list is too short;
- `field` is not in the list (or `Other` without a proposal);
- a length is out of range (concept 1–9 words, L2 10–40, L3 30–115: a little looser than the
  prompt asks);
- the concept name or L2 contains a digit;
- a request refers to the book ("the textbook", "Example 3", "as shown above") or gives picture
  orders ("draw me", "use colours", "animation");
- L2 or L3 shares 8 consecutive words with the chunk. Numbers are not counted (L3 must keep the
  book's numbers), and the concept name is exempt (it may be the book's term);
- the distractors contain the right answer or repeat each other;
- an L3 source page is outside the chunk;
- the concept is not static but has no steps.

Each accepted candidate also gets `L1` and `numbers_not_in_text` (L3 numbers that the source
pages' text does not contain), used later by the number check.

Output: `raw/generate/<chunk_id>.json` (with cost and usage), `rejected.csv`.

### 6.3 dedup

Code: `dedup.py`, `embed.py`.

Two books may teach the same concept on the same example. Duplicates are removed:

- Candidates are grouped by field. Inside a field they are taken one by one, in book order.
  Different fields run in parallel (`dedup.jobs`).
- Each candidate is embedded locally (BAAI/bge-small-en-v1.5 through fastembed; text =
  concept + L2 + L3) and compared with the concepts already kept in its field.
- If the nearest kept concept is below 0.80 cosine similarity, the candidate is new without
  asking a model.
- Otherwise the up to 15 nearest kept concepts (those above 0.70) go to `claude -p`
  (Haiku) with the candidate. The model answers: duplicate or not, which one, and why.
- **Duplicate** = the same concept AND the same main example: a student would get the same
  lesson from both. The same concept from another angle, or on another example, is not a
  duplicate. A broader or narrower concept is not a duplicate.
- If the model fails twice, the candidate is kept (a duplicate costs less than a lost concept).
- Decisions are saved with their order. A later run with more books replays them first and
  compares only the new candidates.

Output: `raw/dedup/<candidate_id>.json`, `concepts.csv`, `duplicates.csv`. A kept candidate's
`concept_id` is its `candidate_id`.

### 6.4 names

Code: `naming.py`.

Different books name the same chapter differently ("Derivatives" / "Differentiation"). Inside
each field:

- Topic names are embedded and grouped: names above 0.80 similarity are linked, and the
  connected groups are formed.
- A name alone in its group keeps its own name (`method = alone`).
- Each group of two or more (at most 40 at a time) goes to `claude -p` (Haiku), which says which
  titles mean the same topic and gives the common name (`method = model`). Answers are cached by
  a hash of the group.
- Subtopic names are joined the same way, inside each common topic.

Output: `name_mapping.csv` (field, kind, parent common name, source name, common name).
`concepts.csv` keeps both the common names (`topic`, `subtopic`) and the book's own
(`topic_source`, `subtopic_source`).

### 6.5 select

Code: `select.py`, `naming.scope_step`.

Three things happen here.

**1. The limit.** If `--max-concepts N` is set, N concepts are chosen, stratified:

- Groups are (field, topic). Every group keeps at least one concept.
- The remaining places are shared in proportion to group sizes (largest remainders first).
- Inside a group, concepts are taken round-robin over its subtopics, so the first n cover as many
  sections as possible.
- If N is smaller than the number of groups, groups are taken in turn across fields.
- The seed is `evaluation.seed` (7). The same limit and seed always give the same selection.
- Saved in `selection.json`. `--all` removes the limit.

**2. The L3 number check** (selected concepts only). pdftotext loses inline formulas. Example:
in OpenStax Calculus Volume 1, Example 4.1, "the radius is 3 cm" is not in the text, only in the
page image. So:

- L3 has no numbers → `no_numbers`.
- Every L3 number is in the source pages' text and the generator did not flag a missing value →
  `text`.
- Otherwise the 1–3 L3 source pages are rendered to PNG (110 dpi) and `claude -p` (Sonnet) gets
  the pictures with L3 and its expected items. It answers whether the example is on the pages,
  whether the values agree and, if not, gives a corrected L3 (values only, no final answer).
  - values agree → `image`;
  - corrected, and the correction passes the length and copy checks → `corrected`
    (the corrected L3 and expected items replace the originals);
  - the example is not on the pages, or the correction fails the checks → `unverified`.

In the trial study, the Lotka-Volterra L3 was `corrected`: the generator had used one starting
point for both plots; the page images showed a family of starting points (U = 1.1 … 2.0) for the
phase curves.

**3. Scope mapping.** If `scope_list.json` exists (the video project's 165 topics), the selected
concepts are mapped to it by `claude -p` (Haiku), 40 per call: the number of the one topic a
concept belongs to, or nothing. Saved in `raw/scope.json`, shown as `scope_no`.

Output: `selection.json`, `raw/numbers/`, `raw/scope.json`, and the rebuilt tables:
`concepts.csv` (all, with `selected`), `prompts.csv` and `references.jsonl` (selected only).

### 6.6 fact-check

Code: `audit.audit`. OpenRouter, `openrouter.text_model` (Qwen3-VL-235B by default).

The hidden references were written by Claude. A model of another family checks them. For each
selected concept it gets the concept, the L3 request and labelled statements:

| Label | Statement | Expected verdict |
|---|---|---|
| A1 | the main idea | true |
| F1… | each fact check | true |
| M1… | each "must not show" mistake | false |
| S1 | "these L3 expected items are correct (values and result)" | true |

It answers `true`, `false` or `unsure` for each, with a reason. A verdict other than the expected
one is a disagreement. The concept is **labelled, not removed**: `fact_check` =
`consistent`, `disagree:<n>`, `unsure:<n>` (or both). Disagreements go to `fact_check.csv` for a
human to read. The report breaks results down by this label.

### 6.7 probe

Code: `probe.py`. `claude -p` (Haiku), 10 L1s per call.

The measured pipeline is Claude-based. A request may happen to match what Claude would draw
anyway. To see this, each selected concept's L1 is given to Haiku: "say in 2–4 sentences what one
picture would show to explain it". The embedding similarity between that answer and the
concept's L3 is `default_similarity`. Concepts are labelled, not filtered. The report shows pass
rates for low (< 0.6), medium (0.6–0.75) and high (≥ 0.75) similarity.

Trial values: 0.71 and 0.77.

### 6.8 bias

Code: `audit.second_references`. OpenRouter, `openrouter.text_model`.

For a random sample of selected concepts (`evaluation.bias_sample`, 100), the second family
writes the hidden reference again, from the same chunk text and the same L2/L3 requests:
`references_second.jsonl`. In `evaluate`, these concepts' pictures are judged a second time
against this reference (measures ending in `@second`). The report compares the pass rates under
the two references (section 9).

### 6.9 run

Code: `run.py`, `adapters/irpipe.py`.

For every prompt × aspect (`run.aspect`, default 9:16 and 16:9) × repeat (`run.repeats`,
default 1), the adapter runs the measured system once. Jobs run in parallel (`run.jobs`, 4).

The irpipe adapter:

```
cd <irpipe> && .venv/bin/irpipe lesson "<prompt>" --frames 1 --aspect <a> --lang en \
                -o <temporary folder> --config <irpipe>/pipeline.toml
```

- It runs in irpipe's own folder with irpipe's own venv (`VIRTUAL_ENV` removed from the
  environment). It gets its own process group, so a timeout (`irpipe.timeout_s`, 1500 s) stops
  its children too.
- Only `runs/<frame>/frame.png` is taken. Every other file is an intermediate output; the
  temporary folder is deleted.
- The cost that irpipe prints (`($0.12)`) is recorded.
- Status:

| Status | Meaning | Tried again? |
|---|---|---|
| `ok` | exit 0 and a valid PNG | no |
| `error` | non-zero exit (e.g. 2: planner error) | only with `--retry-failed` |
| `timeout` | did not finish in time | only with `--retry-failed` |
| `no_image` | finished but no valid picture | only with `--retry-failed` |
| `deferred` | failed for a usage limit ("usage limit", "rate limit", "429", ...) | yes, next time |

  Errors, timeouts and missing pictures are results: the failure rate is a measure. Three
  `deferred` in a row stop the run (the subscription limit is probably reached).

- **pipeline_label** = `irpipe@<git commit>[+modified]|toml:<sha256 of pipeline.toml, 8>|planner:<model>|agent:<model>`.
  Without it, results of different weeks cannot be compared.
- **run_id** = the first 8 hex characters of SHA-1 over (pipeline_label, adapter parameters).
  Running again with the same pipeline version resumes the same run; a new version gets a new
  run_id.
- Pictures are copied to `data/<concept_id>/<level>_<aspect>_<run_id>_<repeat>_<frame>.png`, so
  the 3 levels × 2 aspects of a concept sit side by side.

Output: `raw/run/<job>.json`, `runs.csv`, `images.csv`, `data/`.

Trial (6 jobs, 4 in parallel): every job `ok`, 209–249 s each, irpipe-reported cost
$0.08–0.13 each.

### 6.10 evaluate

Code: `evaluate.py`, `imagecheck.py`, `judge.py`, `judge_prompts/`.

The evaluation looks only at the final picture and the hidden reference. The pipeline's own
files and explanations are never read.

**Programmatic checks** (no model; every `ok` picture):

| Measure | How |
|---|---|
| `prog_valid` | the PNG opens |
| `prog_resolution` | width × height |
| `prog_aspect_ok` | ratio within 2% of the asked aspect |
| `prog_fill` | share of pixels that differ from the background colour by more than 30 |
| `prog_blank` | grey standard deviation < 3, or fill < 0.5% |
| `prog_dhash` | 64-bit difference hash |
| `prog_near_copy` | another concept's picture within 5 bits of dHash |

A picture that the pipeline did not make, or that is invalid, blank or of the wrong aspect,
**fails without the judge**.

**The judge** (OpenRouter, `openrouter.judge_model`, Qwen3-VL-235B-A22B-Instruct by default;
open weights, Apache-2.0, another family than the pipeline). The picture is sent with its long
side at most 1280 pixels, `temperature = 0`, JSON mode. Three calls per picture:

| Call | The judge sees | It answers |
|---|---|---|
| `blind_open` | the picture only (not the request) | every text in the picture; one sentence "what is it teaching?"; rubric: readability, teaching, layout as yes/partly/no with the reason first; error tags (`unreadable_text`, `overlap`, `cut_off`, `overcrowded`, `empty`) |
| `blind_choice` | the picture and 4 options: the right concept + 3 distractors, shuffled with a seed from the image_id | one letter, reason first |
| `referenced` | the picture, the request and the reference's checks | F (fact): contradicts / consistent / not_shown; M (mistake): yes / no; B (expected item, L2/L3 only): yes / no; error tags (`missing_item`, `wrong_info`, `off_topic`) |

**Measures** written to `scores.csv` (with judge model, prompt version and raw file):

| Measure | From |
|---|---|
| `blind_open_answer`, `texts` | blind_open |
| `rubric_readability`, `rubric_teaching`, `rubric_layout` | blind_open (yes 1, partly 0.5, no 0) |
| `tags_blind` | blind_open |
| `L3_number_match` (L3 only) | share of L3's numbers found in the texts the judge read |
| `blind_choice_letter`, `blind_correct` | blind_choice |
| `fact_errors` | number of F checks judged "contradicts" |
| `must_not_hits` | number of M checks judged "yes" |
| `science_error` | 1 if fact_errors + must_not_hits > 0 |
| `fidelity` (L2/L3) | share of B checks judged "yes" |
| `tags_ref` | referenced |
| `passed` | the pass rule below |

**The pass rule.** A picture passes when:

```
blind_correct = 1  AND  science_error = 0  AND  (for L2/L3) fidelity ≥ 0.8
```

The threshold is `evaluation.fidelity_threshold`. If the judge's answers needed for the rule are
missing (fewer than half the checks answered, or a failed call), `passed` is empty, not 0.

Why these three: blind recognition shows the picture teaches the right thing without being told
what to look for; scientific correctness is checked for every level; fidelity asks "did it show
what was asked?", which only makes sense when something specific was asked (L2/L3). L1 is scored
only by measures that do not depend on the reference writer's taste.

All answers are cached in `raw/judge/`, so `evaluate` can be run again for free; only new
pictures cost money. Without an OpenRouter key, only the programmatic checks run.

Expected judge cost: about $0.20 / $0.88 per million input/output tokens (December 2026);
6000 pictures × 3 calls ≈ $15–25.

### 6.11 validate-judge

Code: `validate.py`. Tests the judge without a human set.

| Trial | How | The judge must |
|---|---|---|
| `mirror` | a passing picture flipped left-right | fail it or score it lower |
| `cover` | the middle ~20% of the area painted with the background colour | fail it or score it lower |
| `erase_label` | one word label painted over | fail it or score it lower |
| `change_number` | one number painted over and written wrong | fail it or score it lower |
| `mismatch` | a picture judged against the reference of a concept from another field | fail it |
| `repeat2`, `repeat3` | the same picture judged twice more | give the same verdict |

- The label and number boxes come from the judge model itself (`boxes` prompt; Qwen3-VL gives
  boxes in 0–1000 coordinates).
- "Lower" means: it fails now, or fidelity, a rubric score or the number match dropped, or a
  science error appeared.
- Samples: `evaluation.judge_validation_sample` (50) passing pictures to perturb and pictures to
  mismatch, `evaluation.consistency_sample` (20) to repeat.

Output: `judge_validation.csv` (`caught` = 1/0 per trial), `raw/perturbed/`. The report shows the
catch rate of each trial with a 95% interval.

### 6.12 report

Code: `report.py`.

**Level result.** With several repeats, a level passes for a concept and aspect when at least
half its pictures pass. A pipeline failure counts as a fail.

**Coverage of a concept**, separately for each aspect:

| State | Meaning |
|---|---|
| **Full** | L1 passed: a short request is enough |
| **Partial** | only L2 and/or L3 passed: it explains only when guided |
| **None** | no level passed |
| **Pending** | not every level was measured yet |

Extra flag: **ignores the request** = L1 passed but L3 failed (it teaches the topic but not what
was asked).

`report/index.html` contains:

1. Summary: books, chunks, rejected, duplicates, concepts, prompts, selected concepts per prompt
   writer (generator model), job statuses, errors, and the cost of every step (claude -p as the
   API price equivalent paid by the subscription, OpenRouter as the real price, irpipe as it
   reports; Codex gives no price, so its token counts are shown instead).
   The gallery shows the writer of each concept. The human review page does not: reviewers judge
   the picture without knowing which model wrote the request, so the Claude/Codex comparison
   stays blind.
2. For each run: coverage shares with 95% bootstrap intervals (2000 resamples), the "ignores the
   request" share, breakdowns of the pass rate per level and aspect (by field, default
   similarity, static/stepwise, L3 number check, fact-check, book, prompt writer), error tags, and the
   field → topic → subtopic tree with Full / Partial / None counts. Fields with no concept in the
   books are listed too: they are content gaps.
3. Version comparison when there are two or more runs: paired difference of pass rates with a
   95% bootstrap interval, and win/loss counts; plus the pairwise judge results if `compare` ran.
4. Bias measure (section 9).
5. Judge validation.
6. Human review: per reviewer, agreement with the judge, and the two directions of
   disagreement; Cohen's kappa between two reviewers.
7. Generation checks: fact-check labels, L3 number check statuses, why candidates were rejected,
   proposed new fields (`Other`), fact-check disagreements.
8. The video project's 165-topic scope list: how many concepts each topic got, and their states.

`report/gallery/<field>.html`: for every concept, the hidden reference and every picture with
its prompt, verdict and scores.

`report/review.html`: the human review page (section 6.13).

### 6.13 Human review

There is no dev/test split: every concept is measured, and the two team members check the
pictures themselves.

- `report/review.html` shows one picture at a time with its prompt, concept, the judge's verdict,
  fidelity, the judge's blind answer, and the expected items and checks.
- Keys: `p` pass, `f` fail, `u` unsure, ← → to move. A note can be written. A filter shows all,
  not reviewed, judge passed or judge failed.
- Verdicts are kept in the browser (localStorage). "Download CSV" saves them;
  `irbench add-human --study <name> <csv>` adds them to `human.csv`.

### 6.14 compare

`irbench compare --study <name> --a <run_id> --b <run_id>`: for every prompt and aspect drawn by
both runs, the judge sees both pictures and the expected items, twice, in both orders. A winner
counts only when both orders agree; otherwise the pair is `inconsistent`. Output: `pairwise.csv`.

## 7. Tables and identifiers

### Identifiers

| Id | Form | Example |
|---|---|---|
| `book_id` | SHA-256 of the file, first 12 hex | `011356160e33` |
| `chunk_id` | `<book_id first 6>-c<chunk no, 4 digits>` | `011356-c0001` |
| `candidate_id` / `concept_id` | `<chunk_id>-<order in the chunk>` | `011356-c0001-5` |
| `prompt_id` | `<concept_id>-<level>` | `011356-c0001-5-L3` |
| `run_id` | SHA-1 of (pipeline_label, parameters), first 8 hex | `fbf4eb2d` |
| `image_id` | `<prompt_id>_<aspect>_<run_id>_<repeat>_<frame>` | `011356-c0001-5-L1_16x9_fbf4eb2d_1_1` |

Ids do not change when a study is run again, and they show where a concept came from.

### Columns

| Table | Columns |
|---|---|
| `books.csv` | book_id, title, author, year, pages, language, source_path, license_note, has_text |
| `chunks.csv` | chunk_id, book_id, chapter_title, section_title, page_start, page_end, chars, method (bookmarks/windows), skipped, skip_reason |
| `rejected.csv` | candidate_id, chunk_id, concept, problems, date |
| `duplicates.csv` | candidate_id, candidate_concept, candidate_L2, duplicate_of, similarity, reason, date |
| `name_mapping.csv` | field, kind (topic/subtopic), parent_common_name, source_name, common_name, method (alone/model), date |
| `concepts.csv` | concept_id, book_id, chunk_id, field, field_proposal, topic, subtopic, topic_source, subtopic_source, concept, scope_no, source_pages, L3_source_pages, is_static, order, selected, selection_note, numbers_check, fact_check, default_similarity, system_prompt_version, model, created_at |
| `prompts.csv` | prompt_id, concept_id, level, prompt, generator_model (the model that wrote the concept; L1 is a template around its concept name) |
| `fact_check.csv` | concept_id, kind, statement, verdict, reason, model, date |
| `runs.csv` | run_id, pipeline_label, adapter, parameters, date |
| `images.csv` | image_id, prompt_id, concept_id, level, aspect, run_id, repeat_no, frame_no, frame_count, pipeline_label, file_path, seconds, status, exit_code, created_at |
| `scores.csv` | image_id, measure, value, judge_model, judge_prompt_version, raw_path, date |
| `judge_validation.csv` | trial_id, kind, source_image_id, reference_concept_id, expected, measure, value, caught, date |
| `pairwise.csv` | prompt_id, aspect, run_a, run_b, winner, order1, order2, reason1, reason2, date |
| `human.csv` | image_id, reviewer, verdict (pass/fail/unsure), note, date |
| `errors.csv` | time, step, key, error, detail |

## 8. Models, cost and time

| Step | Model | Through |
|---|---|---|
| generate | claude-sonnet-5-5 and gpt-6.2-sol (effort medium), split by chunk | `claude -p` and `codex exec` |
| L3 number check | claude-sonnet-5-5 (with page images) | `claude -p` |
| dedup, names, scope mapping | claude-haiku-5-5 | `claude -p` |
| probe | claude-haiku-5-5 | `claude -p` |
| fact-check, second reference | qwen/qwen3-vl-235b-a22b-instruct | OpenRouter |
| judge, judge validation, compare | qwen/qwen3-vl-235b-a22b-instruct | OpenRouter |
| embeddings | BAAI/bge-small-en-v1.5 | local (fastembed) |
| measured system | irpipe: planner claude-sonnet-5-5, agent claude-haiku-5-5 | its own `claude -p` |

Every output records its model and prompt version.

**How `claude -p` is called** (`llm/claude.py`): no tools, no MCP servers, no settings, no saved
session, the slash commands off; it runs in an empty temporary folder with a small environment
(PATH, HOME, USER, LANG, LC_ALL, XDG_CONFIG_HOME). The prompt goes in on stdin, the system prompt
from a file, and `--json-schema` makes the answer structured. Pictures go in through
`--input-format stream-json` as image blocks. Nothing of the project reaches the model but what
is sent.

**How `codex exec` is called** (`llm/codex.py`): `--ephemeral` (no saved session),
`--ignore-user-config`, `--ignore-rules`, a read-only sandbox, approvals off, web search and the
extra tools (apps, browser, computer use, image generation) off, in an empty temporary folder
with a small environment. Our system prompt replaces Codex's own agent instructions
(`model_instructions_file`); this also cuts the fixed cost of a call from ~15k to ~6k input
tokens. `--output-schema` makes the answer structured, `-o` writes the last message, `--json`
gives the token usage. Pictures go in with `--image`. Codex reports tokens, not a price, so
`cost_usd` stays empty for its calls. A "usage limit" message counts as a limit, as for Claude.

**How OpenRouter is called** (`llm/openrouter.py`): the chat completions API through `urllib`,
`temperature = 0`, `response_format = json_object`, usage with cost included. Retries with
exponential back-off on 408, 409, 425, 429 and 5xx, and on network errors (4 retries). A broken
JSON answer is asked again once. The provider can be pinned (`openrouter.providers`). The key is
read only from the environment variable `OPENROUTER_API_KEY`; it is never written to a file.

**Measured in the trial study** (2 books, 12 December 2026; claude -p costs are API price
equivalents, paid by the subscription):

| Step | Calls | Cost |
|---|---|---|
| generate | 20 chunks | $1.96 (≈ $0.10 and ~35 s per chunk) |
| dedup | 71 model decisions | $0.07 |
| L3 number check | 1 | $0.04 |
| probe | 1 | < $0.01 |
| run | 6 irpipe jobs | $0.68 as irpipe reports |

**Scale estimates:**

- Generation for the 28 test books (~3250 chunks): about 8 hours with 4 parallel calls, about
  $320 API equivalent.
- 1000 concepts × 3 levels × 2 aspects = 6000 irpipe jobs at 3.5–4 minutes each: about 95 hours
  with 4 parallel jobs, about 50 hours with 8.
- Judge: 6000 pictures × 3 calls ≈ $15–25 on OpenRouter.
- Subscription limits will interrupt long steps; every step resumes (section 10).

## 9. Bias: the same model family on both sides

The measured pipeline uses Claude (Sonnet as planner, Haiku as agent). The benchmark's
prompts and references are also written by Claude. The risk: the pipeline may do well simply
because the requests and the answer key match what Claude would do anyway. The measures taken,
in order of importance:

1. **The detail comes from the book, not from the model.** L2 and L3 carry the book's own
   example, values and angle. The generator extracts and rephrases; it does not invent. The
   planner cannot guess the book's specific example from L1, so the L1–L3 difference is a real
   information difference. The L3 number check makes sure the values are the book's.
2. **L1 is not written by the model.** It is a template around the concept's name.
3. **The answer key is used by its role.** L1 is scored only by reference-independent measures
   (blind recognition, scientific correctness). For L3, the expected items are what the request
   asks for explicitly: "did it draw what was asked?" is not a matter of taste. There is no score
   for "did the planner guess what we had in mind?".
4. **Default-similarity label** (probe). Results are broken down by how close L3 is to what Claude
   would show from L1 alone.
5. **The bias is measured.** For 100 concepts the reference is written again by another family
   (Qwen); the same pictures are scored against both. The report shows both pass rates, their
   paired difference with a 95% interval, and the share of identical verdicts.
6. **The judge is of another family** (Qwen3-VL). This matters more than the generator's family.
6b. **Half of the prompts are written by another family** (since 14 December 2026, Codex /
   OpenAI in split mode). The `model` column of `concepts.csv` says who wrote each concept, so
   pass rates can be compared between Claude-written and Codex-written prompts. A gap there is a
   direct measure of the same-family effect.
7. **The fact-check is of another family**, so a wrong fact in a Claude reference is flagged.
8. **Humans check the pictures** one by one (the review page), and the report shows how often
   they agree with the judge.

## 10. Reliability: resuming, errors, limits

- **Resuming.** Every model answer is saved as `raw/<step>/<key>.json` with `"ok": true` before
  anything is derived from it. A step skips items whose raw file is ok. Tables are rebuilt from
  raw files. So a step that stops (limit, crash, Ctrl-C) continues where it stopped when run
  again, and nothing is paid twice.
- **Errors.** Failed calls are written to `errors.csv` (time, step, key, error, detail) and are
  tried again on the next run of the step (pipeline failures only with `--retry-failed`).
- **Limits.** A `claude -p` or `codex exec` answer that looks like a usage limit stops the step
  with a message (exit code 3). In `generate` the other backend first takes over
  (`generator.fallback`); the step stops only when both are at their limit. Three pipeline jobs deferred for a limit in a row stop the run.
- **One process per study.** A `.lock` file with the process id prevents two irbench processes
  from working on the same study.
- **A backend that cannot be used** (not installed, not logged in): `generate` hands its chunks to
  the other one; any other step stops with the reason.
- **Generation and pipeline runs share the subscription.** Do not run them at the same time.
- **Parallel work** uses a thread pool (`parallel.run_all`) with progress lines; a `Stop`
  raised by any job ends the pool cleanly.
- **Atomic writes.** Tables and JSON files are written beside their target and moved over it.
- **Copyright.** Prompts never copy book text (the 8-word check) and book figures are never
  copied. Requests are original student questions derived from the book's content.
- **Freezing a benchmark version.** When `benchmark_v1` is frozen, the hash of `prompts.csv` is
  recorded and the file does not change; new prompts go into v2.

## 11. Settings

`irbench.toml` (a study's `settings.json` overrides it; flags of `irbench start` are written into
`settings.json`):

| Section | Key | Default | Meaning |
|---|---|---|---|
| `irpipe` | `folder` | `../IR-image-pipeline-1.0` | the measured pipeline |
| | `command` | `.venv/bin/irpipe` | relative to folder |
| | `timeout_s` | 1500 | one irpipe run |
| | `platform` | `""` | irpipe `--platform`, not given by default |
| `generator` | `backend` | split | claude, codex or split |
| | `codex_share` | 0.5 | with split: share of chunks to Codex, fixed by chunk id |
| | `fallback` | true | a backend at its limit hands its chunks to the other |
| | `model` | claude-sonnet-5-5 | the Claude model |
| | `effort` | `""` | the model's default |
| | `max_concepts_per_chunk` | 5 | |
| | `max_chunk_chars` | 60000 | longer chunks are split |
| | `timeout_s` | 900 | one claude -p call (all claude -p steps) |
| | `jobs` | 4 | parallel calls per backend (generate, numbers, probe); split runs twice this |
| | `system_prompt` | generator_v1 | (optional) file name in system_prompts/ |
| `codex` | `model` | gpt-6.2-sol | the Codex model; a step's `codex_model` overrides it |
| | `effort` | medium | a step's `codex_effort` overrides it |
| `dedup` | `backend` | claude | claude or codex; also names and scope mapping |
| | `model` | claude-haiku-5-5 | also names and scope mapping |
| | `jobs` | 8 | fields at once |
| `numbers` | `backend` | claude | claude or codex |
| | `model` | claude-sonnet-5-5 | the L3 number check |
| `selection` | `max_concepts` | false | false = no limit |
| `probe` | `model` | claude-haiku-5-5 | |
| | `batch` | 10 | L1s per call |
| `openrouter` | `key_env` | OPENROUTER_API_KEY | |
| | `judge_model` | qwen/qwen3-vl-235b-a22b-instruct | |
| | `text_model` | qwen/qwen3-vl-235b-a22b-instruct | fact-check and second reference |
| | `providers` | [] | pin providers, e.g. ["deepinfra"] |
| | `json_mode` | true | |
| | `max_side` | 1280 | picture size sent to the judge |
| | `jobs` | 8 | |
| | `timeout_s` | 180 | |
| `run` | `aspect` | ["9:16", "16:9"] | |
| | `repeats` | 1 | |
| | `jobs` | 4 | parallel pipeline runs |
| `evaluation` | `fidelity_threshold` | 0.8 | |
| | `bias_sample` | 100 | |
| | `judge_validation_sample` | 50 | |
| | `consistency_sample` | 20 | |
| | `seed` | 7 | every random sample |
| `embedding` | `model` | BAAI/bge-small-en-v1.5 | |
| | `duplicate_threshold` | 0.80 | below it a candidate is new without asking |
| | `neighbours` | 15 | nearest kept concepts shown to the model |

## 12. Tests

```bash
env -u PYTHONPATH .venv/bin/python -m pytest
```

51 tests. They use a fake `claude` command and a fake `codex` command (both answer any JSON
schema with a minimal object; a `claude.limit` or `codex.limit` file next to them makes them
answer with a usage limit, a `codex.nologin` file with "Not logged in"), a fake
irpipe (draws a PNG; the topic "FAIL" exits with 2) and a fake OpenRouter HTTP server (answers by
system prompt). The end-to-end test runs the whole chain: dedup → names → select → number check →
fact-check → probe → bias → run (18 images) → evaluate → validate-judge → report → add-human.
Unit tests cover chunking, the checks, selection, scoring, coverage, perturbations, the
OpenRouter retry on 429, the adapter's command line, the CLI, `prepare` on a real test book, the
Codex client, the split between Claude and Codex, and the hand-over at a limit or when Codex is
not installed or not logged in.
No test makes a real model call.

The real trial study (`studies/trial`, 2 books, 2 selected concepts, 6 irpipe runs) was run
end to end with real `claude -p` and irpipe calls on 12 December 2026. The OpenRouter steps were
not run against the real service yet (no key on the machine).

## 13. Extending it

- **A new measured system** (e.g. the video pipeline): write an adapter with `label()`,
  `parameters()` and `make(prompt, aspect, workdir) -> Result` (`adapters/base.py`). The prompt
  set and the references stay the same.
- **Video:** `is_static` and `expected_steps` are already generated. Key frames can be scored by
  the same judge; a sequence judge can be added (step order, consistency between frames, how long
  text stays on screen). Blind recognition works the same: "what does this video teach?".
  `images.csv` can become a general `artifacts.csv` with `kind = image / video`.
- **A new field:** concepts that fit no field are `Other` with a proposal; the report lists the
  proposals. `irbench add-field "Name"` adds an approved one and raises the taxonomy version.
- **A new prompt version:** add `system_prompts/generator_v2.md` (or `judge_prompts/*_v2.md`) and
  point the setting to it. Every output records the version it was made with.
- **Another judge:** change `openrouter.judge_model`. Scores record the judge model, so runs with
  different judges can be told apart.

## 14. Known limits and open items

1. The pass threshold (fidelity ≥ 0.8) may be tuned after the first real results.
2. The dedup threshold (0.80) and the chunk target (~15 pages) may be tuned after the first full
   run.
3. The generator default is claude-sonnet-5-5; it can be changed.
4. Five test books (B05, B06, B07, B19, B35) must be downloaded by hand (`books/sources.tsv`).
5. The OpenRouter steps (fact-check, bias, judge, judge validation, compare) are tested only
   against a fake server so far.
6. pdftotext loses inline formulas; the L3 number check covers L3, but L2, the main idea and
   the checks are written from the extracted text.
7. Scanned PDFs (no text layer) are skipped; OCR is not built in.
8. Books without bookmarks are cut into fixed 8-page windows; the printed table of contents is
   not used.

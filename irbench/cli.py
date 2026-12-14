"""irbench command line.

    irbench start                        choose a folder, wait for PDFs, run every step
    irbench <step> --study <name|path>   run one step of a study again (it resumes)
    irbench status --study <name|path>   what is done

Steps: prepare generate dedup names select fact-check probe bias run evaluate validate-judge report
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

from irbench.config import STUDIES
from irbench.store import Study, now

STEPS = ("prepare", "generate", "dedup", "names", "select", "fact-check", "probe", "bias", "run", "evaluate",
         "validate-judge", "report")  # fmt: skip
OPENROUTER_STEPS = {"fact-check", "bias", "evaluate", "validate-judge"}


def say(text: str) -> None:
    print(text, flush=True)


def study_path(name: str) -> Path:
    path = Path(name).expanduser()
    if path.is_dir() or "/" in name:
        return path.resolve()
    return STUDIES / name


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "study"


class Lock:
    """One irbench process per study at a time."""

    def __init__(self, root: Path):
        self.path = root / ".lock"

    def __enter__(self):
        if self.path.exists():
            pid = self.path.read_text().strip()
            if pid.isdigit() and Path(f"/proc/{pid}").exists() and int(pid) != os.getpid():
                raise SystemExit(f"Another irbench process is working on this study (pid {pid}). Wait for it.")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(str(os.getpid()))
        return self

    def __exit__(self, *exc):
        self.path.unlink(missing_ok=True)


def _limit(value: str | None) -> int | None:
    if value is None or str(value).strip().lower() in ("", "all", "none"):
        return None
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("the limit must be at least 1")
    return number


def _aspects(value: str) -> list[str]:
    out = [a.strip() for a in value.split(",") if a.strip()]
    for aspect in out:
        if not re.fullmatch(r"\d+:\d+", aspect):
            raise argparse.ArgumentTypeError(f"not an aspect ratio: {aspect}")
    return out


def pdfs_of(study: Study) -> list[Path]:
    folder = study.settings.get("source_folder")
    if not folder:
        raise SystemExit("This study's PDF folder is not known. Start it with `irbench start`.")
    from irbench.picker import pdfs_in

    return pdfs_in(Path(folder))


def run_step(study: Study, step: str, args: argparse.Namespace) -> str | None:
    """Run one step; returns a reason when it stopped before the end."""
    from irbench.llm.clients import NoKey

    try:
        if step == "prepare":
            from irbench.prepare import prepare

            prepare(study, pdfs_of(study), say)
        elif step == "generate":
            from irbench.generate import generate

            return generate(study, say)
        elif step == "dedup":
            from irbench.dedup import dedup

            return dedup(study, say)
        elif step == "names":
            from irbench.naming import join_names

            join_names(study, say)
        elif step == "select":
            from irbench.naming import scope_step
            from irbench.select import select, verify_numbers

            limit = getattr(args, "max_concepts", "unset")
            if getattr(args, "all", False):
                study = Study.create(study.root, {"selection": {"max_concepts": None}})
            elif limit != "unset":
                study = Study.create(study.root, {"selection": {"max_concepts": limit}})
            select(study, study.settings.get("selection.max_concepts"), say)
            stopped = verify_numbers(study, say)
            if not stopped:
                scope_step(study, say)
            return stopped
        elif step == "fact-check":
            from irbench.audit import audit

            audit(study, say)
        elif step == "probe":
            from irbench.probe import probe

            return probe(study, say)
        elif step == "bias":
            from irbench.audit import second_references

            second_references(study, say)
        elif step == "run":
            from irbench.run import run

            return run(study, say, retry_failed=getattr(args, "retry_failed", False))
        elif step == "evaluate":
            from irbench.evaluate import evaluate

            evaluate(study, say)
        elif step == "validate-judge":
            from irbench.validate import validate

            validate(study, say)
        elif step == "report":
            from irbench.report import write_report

            write_report(study, say)
        else:
            raise SystemExit(f"unknown step: {step}")
    except NoKey as exc:
        say(f"{step} skipped: {exc}")
    return None


def cmd_start(args: argparse.Namespace) -> int:
    from irbench.picker import choose_folder, wait_for_pdfs

    interactive = not args.yes and sys.stdin.isatty()
    folder = Path(args.folder).expanduser().resolve() if args.folder else choose_folder()
    if folder is None:
        say("No folder chosen.")
        return 1
    pdfs = wait_for_pdfs(folder, interactive=interactive, say=say)
    name = args.name or slug(folder.name)
    root = study_path(name)
    resumed = (root / "settings.json").exists()
    override: dict = {"source_folder": str(folder)}
    limit = getattr(args, "max_concepts", "unset")
    if limit == "unset":
        if resumed:
            limit = Study(root).settings.get("selection.max_concepts") or None
        elif interactive:
            limit = _limit(input("Maximum number of concepts (empty = all): ").strip())
        else:
            limit = None
    override["selection"] = {"max_concepts": limit}
    if args.model:
        override["generator"] = {"model": args.model}
    if args.backend:
        override.setdefault("generator", {})["backend"] = args.backend
    if args.codex_share is not None:
        override.setdefault("generator", {})["codex_share"] = args.codex_share
    if args.sample_chunks:
        override.setdefault("generator", {})["sample_chunks"] = args.sample_chunks
    if args.aspect:
        override["run"] = {"aspect": args.aspect}
    if args.repeats:
        override.setdefault("run", {})["repeats"] = args.repeats
    if args.run_jobs:
        override.setdefault("run", {})["jobs"] = args.run_jobs
    study = Study.create(root, override)
    settings = study.settings
    say(f"\nStudy: {root}{' (resuming)' if resumed else ''}\n"
        f"  PDFs: {len(pdfs)} · limit: {limit if limit is not None else 'none'}"
        f" · generator: {_generator(settings)} · aspects: {', '.join(settings.get('run.aspect'))}"
        f" · repeats: {settings.get('run.repeats')}")  # fmt: skip
    from irbench.llm.openrouter import key_from_env

    key_name = settings.get("openrouter.key_env", "OPENROUTER_API_KEY")
    if not key_from_env(key_name):
        say(f"  Warning: {key_name} is not set. The fact-check, bias, judge and judge-validation steps"
            " will be skipped.")  # fmt: skip
    steps = list(STEPS)
    if args.stop_after:
        steps = steps[: steps.index(args.stop_after) + 1]
    with Lock(root):
        for step in steps:
            say(f"\n== {step} ==")
            if step == "run" and interactive and not _confirm_run(study):
                say(f"Run skipped. Start it later with `irbench run --study {name}`.")
                break
            stopped = run_step(study, step, argparse.Namespace())
            if stopped:
                say(f"\nStopped ({step}): {stopped}\n"
                    f"Resume with: irbench start --folder '{folder}' --name {name}")  # fmt: skip
                return 3
    say(f"\nDone: {root}")
    return 0


def _confirm_run(study: Study) -> bool:
    prompts = len(study.table("prompts").read())
    aspects = len(study.settings.get("run.aspect", []))
    repeats = int(study.settings.get("run.repeats", 1))
    jobs = prompts * aspects * repeats
    hours = jobs * 4 / 60 / max(1, int(study.settings.get("run.jobs", 4)))
    answer = input(f"Pipeline run: {prompts} prompts x {aspects} aspects x {repeats} repeats = {jobs} jobs"
                   f" (roughly {hours:.1f} hours). Start? [Y/n] ").strip().lower()  # fmt: skip
    return answer in ("", "y", "yes")


def cmd_step(args: argparse.Namespace) -> int:
    root = study_path(args.study)
    if not (root / "settings.json").exists():
        raise SystemExit(f"No such study: {root}")
    study = Study(root)
    with Lock(root):
        stopped = run_step(study, args.command, args)
    return 3 if stopped else 0


def cmd_status(args: argparse.Namespace) -> int:
    root = study_path(args.study)
    study = Study(root)
    rows = [
        ("Books", len(study.table("books").read())),
        ("Chunks", len(study.table("chunks").read())),
        ("Chunks generated (raw/generate)", _count(study, "generate")),
        ("Rejected candidates", len(study.table("rejected").read())),
        ("Dedup decisions", _count(study, "dedup")),
        ("Concepts", len(study.table("concepts").read())),
        ("Prompts", len(study.table("prompts").read())),
        ("Run jobs (raw/run)", _count(study, "run")),
        ("Image rows", len(study.table("images").read())),
        ("Score rows", len(study.table("scores").read())),
        ("Errors logged", len(study.table("errors").read())),
    ]
    say(f"{root}")
    for name, value in rows:
        say(f"  {name:32} {value}")
    return 0


def _count(study: Study, step: str) -> int:
    folder = study.path("raw", step)
    return sum(1 for _ in folder.glob("*.json")) if folder.exists() else 0


def cmd_compare(args: argparse.Namespace) -> int:
    from irbench.compare import compare

    study = Study(study_path(args.study))
    with Lock(study.root):
        compare(study, args.a, args.b, say)
    return 0


def cmd_human(args: argparse.Namespace) -> int:
    from irbench.report import add_human

    study = Study(study_path(args.study))
    added = add_human(study, Path(args.csv))
    say(f"{added} new human verdicts added -> {study.path('human.csv')}")
    return 0


def cmd_add_field(args: argparse.Namespace) -> int:
    from irbench.taxonomy import add_field

    version = add_field(args.name)
    say(f"'{args.name}' added to the field list. Taxonomy version: {version}")
    return 0


def _generator(settings) -> str:
    mode = settings.get("generator.backend", "claude")
    claude, codex = settings.get("generator.model"), settings.get("codex.model")
    if mode == "split":
        return f"split {1 - float(settings.get('generator.codex_share', 0.5)):.0%} {claude} / {codex}"
    return codex if mode == "codex" else claude


def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(prog="irbench", description="'I don't understand' benchmark from textbook PDFs.")
    commands = top.add_subparsers(dest="command", required=True)
    start = commands.add_parser("start", help="choose a folder, wait for PDFs, run every step")
    start.add_argument("--folder", help="PDF folder (if not given, a folder dialog opens)")
    start.add_argument("--name", help="study name (default: the folder's name)")
    start.add_argument("--max-concepts", type=_limit, default=argparse.SUPPRESS,
                       help="maximum number of concepts (empty/all = no limit)")  # fmt: skip
    start.add_argument("--model", help="generator Claude model (default in irbench.toml: claude-sonnet-5-5)")
    start.add_argument("--backend", choices=["claude", "codex", "split"],
                       help="who writes the concepts (default in irbench.toml: split)")  # fmt: skip
    start.add_argument("--codex-share", type=float, help="with --backend split: the share of chunks Codex writes")
    start.add_argument("--aspect", type=_aspects, help="aspect ratios, e.g. 9:16,16:9")
    start.add_argument("--repeats", type=int, help="how many times each prompt is run")
    start.add_argument("--run-jobs", type=int, help="pipeline runs at once (default in irbench.toml: 4)")
    start.add_argument("--sample-chunks", type=int,
                       help="quick study: generate from only this many chunks, one per book in turn")  # fmt: skip
    start.add_argument("--stop-after", choices=STEPS, help="stop after this step")
    start.add_argument("--yes", action="store_true", help="ask nothing")
    start.set_defaults(func=cmd_start)
    for step in STEPS:
        command = commands.add_parser(step, help=f"run the {step} step")
        command.add_argument("--study", required=True, help="study name or folder")
        if step == "select":
            command.add_argument("--max-concepts", type=_limit, default=argparse.SUPPRESS, help="a new limit")
            command.add_argument("--all", action="store_true", help="remove the limit")
        if step == "run":
            command.add_argument("--retry-failed", action="store_true",
                                 help="also run again the jobs that failed in the pipeline")  # fmt: skip
        command.set_defaults(func=cmd_step)
    status = commands.add_parser("status", help="what is done in a study")
    status.add_argument("--study", required=True)
    status.set_defaults(func=cmd_status)
    pair = commands.add_parser("compare", help="compare two runs (run_id) side by side with the judge")
    pair.add_argument("--study", required=True)
    pair.add_argument("--a", required=True, help="run_id A")
    pair.add_argument("--b", required=True, help="run_id B")
    pair.set_defaults(func=cmd_compare)
    human = commands.add_parser("add-human", help="add the CSV downloaded from the review page")
    human.add_argument("--study", required=True)
    human.add_argument("csv")
    human.set_defaults(func=cmd_human)
    field = commands.add_parser("add-field", help="add an approved new field to the taxonomy")
    field.add_argument("name")
    field.set_defaults(func=cmd_add_field)
    return top


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        return int(args.func(args) or 0)
    except KeyboardInterrupt:
        say(f"\nInterrupted ({now()}). The same command resumes where it stopped.")
        return 130


if __name__ == "__main__":
    raise SystemExit(main())

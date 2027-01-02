"""factoryctl: the deterministic side of the factory. Agents recommend; this decides.

Run as ``sh <plugin>/py.sh <plugin>/factoryctl.py <command> ...`` from the app repo root.
Every command prints one JSON object on stdout; errors exit 1 with {"error": ...}.
"""

import argparse
import json
from pathlib import Path
from typing import TypeGuard

from factory import (
    azure,
    board,
    config,
    finish,
    followup,
    gate,
    git,
    guide,
    job,
    lessons,
    new,
    pulls,
    record,
    runs,
    screens,
    spec,
    spec_store,
)

ERRORS = (
    FileNotFoundError,
    record.JobError,
    spec.SpecError,
    config.ConfigError,
    git.GitError,
    pulls.PullError,
    new.NewAppError,
    lessons.LessonError,
)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="factoryctl", description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="app repo root")
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check-spec")
    check.add_argument("spec", type=Path)
    check.add_argument("--draft", action="store_true", help="any status; open questions allowed")
    sub.add_parser("spec-draft-path")
    save = sub.add_parser("spec-save")
    save.add_argument("--slug", required=True)
    sub.add_parser("start").add_argument("spec", type=Path)
    for name in ("next", "gate", "finish", "publish", "followup", "reapprove", "show"):
        sub.add_parser(name).add_argument("job")
    complete = sub.add_parser("complete")
    complete.add_argument("job")
    complete.add_argument("stage")
    for name in ("block", "resume", "revise", "keep-tests", "wrong-test", "note", "abandon"):
        cmd = sub.add_parser(name)
        cmd.add_argument("job")
        cmd.add_argument("text")
    sub.add_parser("status")
    sub.add_parser("azure")
    sub.add_parser("runs").add_argument("job", nargs="?")
    for name in board.VIEWS:
        live = sub.add_parser(name)
        live.add_argument("--port", type=int, default=0)
        how = live.add_mutually_exclusive_group()
        how.add_argument("--window", action="store_true", help="start it in a window of its own")
        how.add_argument("--browser", action="store_true", help="open the page in the browser")
    wait = sub.add_parser("wait")
    wait.add_argument("job")
    wait.add_argument("--minutes", type=float, default=9.0)
    new_app = sub.add_parser("new")
    new_app.add_argument("spec", type=Path)
    new_app.add_argument("--owner", required=True)
    new_app.add_argument("--workdir", type=Path, default=Path.cwd())
    new_app.add_argument("--template", default=new.DEFAULT_TEMPLATE)
    new_app.add_argument("--private", action="store_true")
    lesson = sub.add_parser("lesson")
    lesson_sub = lesson.add_subparsers(dest="lesson_command", required=True)
    add = lesson_sub.add_parser("add")
    add.add_argument("text")
    add.add_argument("--agents", default="")
    add.add_argument("--layers", default="")
    lesson_sub.add_parser("seen").add_argument("id")
    lesson_sub.add_parser("list")
    return parser


def _split(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def _spec_summary(path: Path, draft: bool = False) -> dict:
    found = spec.load_draft(path) if draft else spec.load(path)
    screens.check(path)
    return {
        "id": found.id,
        "title": found.title,
        "app": found.app,
        "type": found.type,
        "layers": list(found.layers),
        "criteria": list(found.criteria),
        "open_questions": spec.open_questions(path),
    }


JOB_SUMMARY = (
    "id",
    "stage",
    "queue",
    "status",
    "blocked_reason",
    "gate_failures",
    "review_round",
    "branch",
)


def _is_job(value: object) -> TypeGuard[dict]:
    return isinstance(value, dict) and "events" in value and "id" in value


def compact(result: object) -> object:
    """A job, alone or under "job", cut to the fields the orchestrator acts on.

    The full record grows with every event; `factoryctl show` still prints it.
    """
    if _is_job(result):
        return {key: result.get(key) for key in JOB_SUMMARY}
    if isinstance(result, dict) and _is_job(result.get("job")):
        return {**result, "job": compact(result["job"])}
    return result


def _status(root: Path) -> dict:
    keys = ("id", "title", "stage", "status", "blocked_reason", "gate_failures", "review_round")
    return {"jobs": [{key: item[key] for key in keys} for item in job.list_jobs(root)]}


def _lesson(root: Path, args: argparse.Namespace) -> dict:
    if args.lesson_command == "add":
        return lessons.add(root, args.text, _split(args.agents), _split(args.layers))
    if args.lesson_command == "seen":
        return lessons.seen(root, args.id)
    return {"lessons": lessons.all_lessons(root), "promote": lessons.to_promote(root)}


def _page(root: Path, args: argparse.Namespace) -> dict | None:
    if args.window:
        return board.open_window(root, args.command)
    return board.serve(root, args.port, args.browser, args.command)


def _new(args: argparse.Namespace) -> dict:
    app = new.create(args.spec, args.owner, args.workdir.resolve(), args.template, args.private)
    return {
        "app": str(app),
        "visibility": "private" if args.private else "public",
        "azure": spec.load(args.spec).azure,
        "next": guide.remaining(app),
    }


def dispatch(args: argparse.Namespace) -> object:
    """Run one command and return what to print. Spec paths are relative to the root."""
    root = args.root.resolve()
    if getattr(args, "spec", None) is not None:
        args.spec = (root / args.spec).resolve()
    commands = {
        "check-spec": lambda: _spec_summary(args.spec, args.draft),
        "spec-draft-path": lambda: {"path": str(spec_store.draft_path(root))},
        "spec-save": lambda: spec_store.save(root, spec_store.draft_path(root), args.slug),
        "start": lambda: job.start(root, args.spec),
        "next": lambda: job.next_action(root, args.job),
        "complete": lambda: job.complete(root, args.job, args.stage),
        "gate": lambda: gate.run(root, args.job),
        "finish": lambda: finish.run(root, args.job),
        "publish": lambda: followup.publish(root, args.job),
        "followup": lambda: followup.reopen(root, args.job),
        "block": lambda: job.block(root, args.job, args.text),
        "resume": lambda: job.resume(root, args.job, args.text),
        "revise": lambda: job.revise(root, args.job, args.text),
        "keep-tests": lambda: job.keep_tests(root, args.job, args.text),
        "wrong-test": lambda: job.wrong_test(root, args.job, args.text),
        "note": lambda: job.note(root, args.job, args.text),
        "abandon": lambda: job.abandon(root, args.job, args.text),
        "reapprove": lambda: job.reapprove(root, args.job),
        "show": lambda: job.load(root, args.job),
        "status": lambda: _status(root),
        "azure": lambda: azure.status(root),
        "runs": lambda: runs.load(root, args.job) if args.job else runs.compare(root),
        **dict.fromkeys(board.VIEWS, lambda: _page(root, args)),
        "wait": lambda: job.wait_for_person(root, args.job, args.minutes * 60),
        "new": lambda: _new(args),
        "lesson": lambda: _lesson(root, args),
    }
    return commands[args.command]()


def main(argv: list[str]) -> int:
    """Entry point: print the command's JSON result, or the error and exit 1."""
    args = _parser().parse_args(argv)
    try:
        result = dispatch(args)
    except ERRORS as error:
        print(json.dumps({"error": str(error)}))
        return 1
    if result is None:
        return 0
    if args.command != "show":
        result = compact(result)
    print(json.dumps(result, default=str, separators=(",", ":")))
    return 0

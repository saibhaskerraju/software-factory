"""What a job's files are called, and how to read a person's notes on it. Writes nothing."""

from pathlib import Path

JOBS_DIR = Path(".factory/jobs")
PLANS_DIR = Path("docs/plans")


class JobError(Exception):
    """The requested step is not allowed now; the message says what to do."""


def job_dir(root: Path, job_id: str) -> Path:
    """Local, uncommitted folder holding a job's state, briefs and reports."""
    return root / JOBS_DIR / job_id


def plan_path(job_id: str) -> Path:
    """Where the planner writes the plan for a job."""
    return PLANS_DIR / f"{job_id}.md"


def review_path(job: dict, reviewer: str, round_: int | None = None) -> Path:
    """Where a reviewer writes its findings for a round, the current one by default."""
    round_ = round_ or job["review_round"]
    return JOBS_DIR / job["id"] / "reviews" / f"{reviewer}-r{round_}.md"


def is_fix(job: dict) -> bool:
    """A small fix: it has no plan. A job file from before job types is a feature."""
    return job.get("type") == "fix"


def note_text(note: object) -> str:
    """An answer's text. A note from an older job file is a plain string."""
    return note["text"] if isinstance(note, dict) else str(note)


def note_stage(note: object) -> str:
    """The stage an answer unblocked, or "earlier" for a note from an older job file."""
    return note["stage"] if isinstance(note, dict) else "earlier"


def spent(note: object) -> bool:
    return bool(note["spent"]) if isinstance(note, dict) else False


def kind(stage: str) -> str:
    return "build" if stage.startswith("build:") else stage

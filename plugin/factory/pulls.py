"""A job's pull request on GitHub, through `gh api` (REST only, so it works everywhere).

Comments are other people's words, and an agent will act on them. Only those from
people who can write to the repo are passed on; the rest are listed for a person.
"""

import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

PAGE = 100
WRITERS = ("admin", "write")
FAILED = ("failure", "timed_out", "startup_failure")
REPO = "repos/{owner}/{repo}"  # gh fills these in from the git remote
LOG_NOISE = re.compile(r"^\ufeff?\d{4}-\d\d-\d\dT[\d:.]+Z ?|\x1b\[[0-9;]*m", re.MULTILINE)


class PullError(Exception):
    """GitHub refused or could not be reached; the message says what it answered."""


@dataclass(frozen=True)
class Comment:
    """Something a person wrote on the pull request."""

    key: str  # stable across runs, to know which ones a job has dealt with
    author: str
    url: str
    text: str
    place: str  # "path:line" for a comment on code, else ""


@dataclass(frozen=True)
class Check:
    """A failed check on the pull request's latest commit."""

    name: str
    url: str
    log: str


def _gh(root: Path, path: str, method: str = "GET", body: dict | None = None) -> str:
    command = ["gh", "api", "--method", method, path]
    command += ["--input", "-"] if body is not None else []
    try:
        result = subprocess.run(
            command,
            cwd=root,
            input=json.dumps(body) if body is not None else None,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except FileNotFoundError as error:
        raise PullError("the GitHub CLI 'gh' is not installed; install it and sign in") from error
    if result.returncode != 0:
        raise PullError(f"gh api {path}: {result.stderr.strip() or result.stdout.strip()}")
    return result.stdout


def get(root: Path, path: str) -> dict:
    """One answer of GitHub's API, read only."""
    return json.loads(_gh(root, path))


def _list(root: Path, path: str, key: str = "") -> list[dict]:
    """Every page of a list; key names the list when the answer wraps it in an object."""
    found: list[dict] = []
    page = 1
    while True:
        joiner = "&" if "?" in path else "?"
        answer = json.loads(_gh(root, f"{path}{joiner}per_page={PAGE}&page={page}"))
        items = answer[key] if key else answer
        found += items
        if len(items) < PAGE:
            return found
        page += 1


def find(root: Path, branch: str) -> dict | None:
    """The open pull request from this repo's branch, or None."""
    for pull in _list(root, f"{REPO}/pulls?state=open"):
        head, base = pull["head"], pull["base"]
        same_repo = head["repo"] and head["repo"]["id"] == base["repo"]["id"]
        if head["ref"] == branch and same_repo:
            return pull
    return None


def is_private(root: Path) -> bool:
    """True unless anyone can see the repo."""
    return json.loads(_gh(root, REPO))["private"]


def conflicts(root: Path, number: int) -> bool:
    """True when the pull request conflicts with its base. Only its own page says so."""
    return json.loads(_gh(root, f"{REPO}/pulls/{number}")).get("mergeable") is False


def create(root: Path, branch: str, base: str, title: str, body: str) -> dict:
    """Open a pull request; with no base, into the repo's default branch."""
    base = base or json.loads(_gh(root, REPO))["default_branch"]
    fields = {"head": branch, "base": base, "title": title, "body": body}
    return json.loads(_gh(root, f"{REPO}/pulls", "POST", fields))


def append(root: Path, pull: dict, section: str) -> None:
    """Add a section to the pull request's text once, keeping what is there."""
    body = pull.get("body") or ""
    if section.splitlines()[0] in body:
        return
    text = f"{body.rstrip()}\n\n{section}"
    _gh(root, f"{REPO}/pulls/{pull['number']}", "PATCH", {"body": text})


def comments(root: Path, number: int) -> tuple[list[Comment], list[Comment]]:
    """What people wrote: from those who can write to the repo, and from anyone else."""
    found = [
        *_comments(root, f"{REPO}/pulls/{number}/reviews", "review"),
        *_comments(root, f"{REPO}/pulls/{number}/comments", "code"),
        *_comments(root, f"{REPO}/issues/{number}/comments", "comment"),
    ]
    trusted = {author for author in {c.author for c in found} if _can_write(root, author)}
    return (
        [c for c in found if c.author in trusted],
        [c for c in found if c.author not in trusted],
    )


def _comments(root: Path, path: str, kind: str) -> list[Comment]:
    return [
        Comment(
            key=f"{kind}:{item['id']}",
            author=(item.get("user") or {}).get("login", "(deleted user)"),
            url=item["html_url"],
            text=item["body"].strip(),
            place=_place(item),
        )
        for item in _list(root, path)
        if (item.get("body") or "").strip() and item.get("state") != "PENDING"
    ]


def _place(item: dict) -> str:
    line = item.get("line") or item.get("original_line")
    path = item.get("path") or ""
    return f"{path}:{line}" if path and line else path


def _can_write(root: Path, login: str) -> bool:
    """True for a person with write access. Unknown users and apps have none."""
    if not re.fullmatch(r"[A-Za-z0-9-]+", login):
        return False
    try:
        answer = json.loads(_gh(root, f"{REPO}/collaborators/{login}/permission"))
    except PullError as error:
        if "404" in str(error):
            return False
        raise
    return answer.get("permission") in WRITERS


def checks(root: Path, commit: str) -> tuple[list[Check], list[str]]:
    """The commit's failed checks with their logs, and the names of those still running."""
    found = _list(root, f"{REPO}/commits/{commit}/check-runs", "check_runs")
    running = [c["name"] for c in found if c["status"] != "completed"]
    failed = [
        Check(c["name"], c["html_url"], _log(root, c)) for c in found if c["conclusion"] in FAILED
    ]
    return failed, running


def _log(root: Path, check: dict) -> str:
    """A GitHub Actions job's log up to its last error; for another app, its summary."""
    if check["app"]["slug"] != "github-actions":
        output = check.get("output") or {}
        return "\n".join(filter(None, (output.get("title"), output.get("summary"))))
    text = LOG_NOISE.sub("", _gh(root, f"{REPO}/actions/jobs/{check['id']}/logs"))
    end = text.rfind("##[error]")
    return text if end < 0 else text[: text.find("\n", end) + 1 or None]

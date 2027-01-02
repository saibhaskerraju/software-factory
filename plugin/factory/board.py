"""factoryctl board and guide: one page with the steps to take and the live job.

It listens on 127.0.0.1 only, behind a random token in the URL. It decides
nothing: it reads the job files, and its buttons call the same job functions as
`factoryctl resume`, `revise` and `abandon`. It runs no command: the steps are to copy.
"""

import hmac
import json
import os
import secrets
import subprocess
import sys
import time
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import cast
from urllib.parse import parse_qs, urlparse

from factory import config, guide, record, routing
from factory import job as job_mod

STATIC = Path(__file__).resolve().parent.parent / "board"
HTML, CSS = "text/html; charset=utf-8", "text/css; charset=utf-8"
SCRIPTS = ("three.min.js", "kit.js", "hall.js", "view.js", "board.js", "guide.js")
FILES = {
    "/": ("index.html", HTML),
    "/board.css": ("board.css", CSS),
    **{f"/{name}": (name, "text/javascript; charset=utf-8") for name in SCRIPTS},
}
# The page's own code and style hold nothing about the app: no token needed.
PUBLIC = tuple(path for path in FILES if path != "/")
ACTIONS = {"resume": job_mod.resume, "revise": job_mod.revise, "abandon": job_mod.abandon}
UNFINISHED = ("running", "blocked")
FIXES = ("fix-tests", "fix")
STEP_NAMES = {
    "plan": "Plan",
    "approve": "Your approval",
    "tests": "Write tests",
    "build:db": "Build data",
    "build:api": "Build API",
    "build:web": "Build web",
    "gate": "The gate",
    "fix-tests": "Fix the tests",
    "fix": "Fix",
    "review": "Review",
    "finish": "Pack the job",
}
# The stages no agent works.
WORKERS = {"approve": "you", "gate": "factory code", "finish": "factory code"}
POLL_SECONDS, HEARTBEAT_SECONDS = 0.5, 15.0
LOCAL_HOSTS = ("127.0.0.1", "localhost")
SCRIPT = STATIC.parent / "factoryctl.py"
# subprocess.CREATE_NEW_CONSOLE, which Python defines on Windows only.
NEW_CONSOLE = 0x00000010
# The two views of the page, and the command that opens each.
VIEWS = ("board", "guide")
WINDOW_TEXT = """Factory page of {name}

{url}

It opens in your browser. The link works only on this computer; do not share it.
Close this window to stop the page. The job does not need it.
"""


def at(job: dict) -> str:
    """The step the job stands at; a plan that waits for a person has its own."""
    waits = job["status"] == "blocked" and job.get("plan_review") == "waiting"
    return "approve" if waits else job["stage"]


def worker(step: str, reviewers: list[str]) -> str:
    """Who works a step: you, factory code, or the agents by name."""
    if step == "review":
        return ", ".join(reviewers)
    return WORKERS.get(step) or f"{routing.agent_for(step)} agent"


def steps(job: dict) -> list[dict]:
    """The job's steps in order. A fix is shown only while the job is being fixed."""
    path = routing.stages(tuple(job["layers"]), job.get("type", "feature"))
    if "plan" in path:
        path.insert(path.index("plan") + 1, "approve")
    if job["stage"] in FIXES:
        path.insert(path.index("gate") + 1, job["stage"])
    return [
        {"id": step, "name": STEP_NAMES[step], "who": worker(step, job["reviewers"])}
        for step in path
    ]


def question(job: dict) -> dict | None:
    """What a stopped job asks. An approval needs no words of its own; an answer does."""
    if job["status"] != "blocked":
        return None
    if job.get("plan_review") == "waiting":
        kind = "plan"
    else:
        kind = "change" if job.get("change_review") else "answer"
    # The commands that follow are for a terminal; the page has buttons for them.
    return {"kind": kind, "text": (job["blocked_reason"] or "").split(job_mod.HOW_TO_ANSWER)[0]}


def view(job: dict, app: config.AppConfig) -> dict:
    """What the board shows of a job, and nothing else."""
    return {
        **{key: job[key] for key in ("id", "title", "status", "layers", "reviewers")},
        "criteria": len(job.get("criteria", [])),
        "at": at(job),
        "steps": steps(job),
        "question": question(job),
        "gate": {"failures": job["gate_failures"], "limit": app.max_gate_failures},
    }


def current(jobs: list[dict]) -> dict | None:
    """The job to show: the unfinished one that changed last, or else the last one."""
    return max(
        jobs,
        key=lambda job: (job["status"] in UNFINISHED, job["events"][-1]["at"]),
        default=None,
    )


def state(root: Path) -> dict:
    """The app's name and its current job, if it has one."""
    app = config.load(root)
    job = current(job_mod.list_jobs(root))
    return {"app": app.name, "job": view(job, app) if job else None}


def page(root: Path, key: str = "") -> dict:
    """Everything the page shows: the steps of a track, and the job of its app."""
    track = guide.find(root, key)
    job = state(track.app_root) if track.app_root else {"app": track.app, "job": None}
    return {**job, "guide": guide.view(root, track.key)}


def version(root: Path) -> tuple:
    """Changes whenever a file the page shows changes."""
    found = []
    for path in guide.watched(root):
        try:
            info = path.stat()
        except OSError:
            continue
        found.append((str(path), info.st_mtime_ns, info.st_size))
    return tuple(sorted(found))


def act(root: Path, job_id: str, action: str, text: str) -> dict:
    """Run one button's action through the job module; JobError if it is refused."""
    if action not in ACTIONS:
        raise record.JobError(f"unknown action '{action}'")
    if not text.strip():
        raise record.JobError("write something first")
    result = ACTIONS[action](root, job_id, text.strip())
    return {key: result.get(key) for key in ("id", "stage", "status", "blocked_reason")}


class BoardServer(ThreadingHTTPServer):
    """The HTTP server, holding the app root and the access token."""

    daemon_threads = True

    def __init__(self, root: Path, port: int, view: str = VIEWS[0]) -> None:
        super().__init__(("127.0.0.1", port), Handler)
        self.root = root
        self.view = view
        self.token = secrets.token_urlsafe(18)

    @property
    def url(self) -> str:
        """The address to open, token included."""
        return f"http://127.0.0.1:{self.server_port}/?token={self.token}&view={self.view}"


class Handler(BaseHTTPRequestHandler):
    """GET: the page, state and the event stream. POST: the buttons."""

    @property
    def board(self) -> BoardServer:
        """The server that holds the app root and the token."""
        return cast(BoardServer, self.server)

    def do_GET(self) -> None:
        url = urlparse(self.path)
        query = parse_qs(url.query)
        token, track = (query.get(name, [""])[0] for name in ("token", "track"))
        if not self._trusted(token, public=url.path in PUBLIC):
            return
        if url.path in FILES:
            name, kind = FILES[url.path]
            self._send((STATIC / name).read_bytes(), kind)
        elif url.path == "/api/state":
            self._json(page(self.board.root, track))
        elif url.path == "/api/events":
            self._stream(track)
        else:
            self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        """/api/jobs/<id>/<action> or /api/steps/<id>; the token must come in a header."""
        if not self._trusted(self.headers.get("X-Factory-Token", "")):
            return
        parts = urlparse(self.path).path.strip("/").split("/")
        length = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
            text, track = str(body.get("text", "")), str(body.get("track", ""))
            match parts:
                case ["api", "jobs", job_id, action]:
                    self._json(act(self._app_root(track), job_id, action, text))
                case ["api", "steps", step]:
                    guide.tick(self.board.root, track, step, text)
                    self._json(page(self.board.root, track))
                case _:
                    self.send_error(HTTPStatus.NOT_FOUND)
        except (ValueError, record.JobError, FileNotFoundError) as error:
            self._json({"error": str(error)}, HTTPStatus.CONFLICT)

    def _app_root(self, track: str) -> Path:
        """The app whose job the page shows; the page only names one of the known tracks."""
        found = guide.find(self.board.root, track).app_root
        if found is None:
            raise record.JobError("this app does not exist yet")
        return found

    def _trusted(self, token: str, public: bool = False) -> bool:
        """Only this machine, by name (no DNS rebinding), with the token."""
        host = (self.headers.get("Host") or "").rpartition(":")[0]
        if host in LOCAL_HOSTS and (public or hmac.compare_digest(token, self.board.token)):
            return True
        self.send_error(HTTPStatus.FORBIDDEN, "open the URL factoryctl board printed")
        return False

    def _send(self, body: bytes, kind: str, status: HTTPStatus = HTTPStatus.OK) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, data: object, status: HTTPStatus = HTTPStatus.OK) -> None:
        self._send(json.dumps(data, default=str).encode(), "application/json", status)

    def _stream(self, track: str) -> None:
        """Server-sent events: the whole page each time a file it shows changes."""
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        last, quiet = None, 0.0
        try:
            while True:
                current = version(self.board.root)
                if current != last:
                    payload = json.dumps(page(self.board.root, track), default=str)
                    self.wfile.write(f"data: {payload}\n\n".encode())
                    last, quiet = current, 0.0
                elif quiet >= HEARTBEAT_SECONDS:
                    self.wfile.write(b": still here\n\n")
                    quiet = 0.0
                self.wfile.flush()
                time.sleep(POLL_SECONDS)
                quiet += POLL_SECONDS
        except (BrokenPipeError, ConnectionResetError):
            return

    def log_message(self, format: str, *args: object) -> None:
        """Quiet: the board's terminal shows only its URL."""


def _named(root: Path, view: str) -> str:
    """What the page is about. Only the guide also works before there is an app."""
    started = (root / guide.MANIFEST).is_file()
    return config.load(root).name if started or view == "board" else root.name


def own_window(root: Path, view: str = VIEWS[0], windows: bool = os.name == "nt") -> str:
    """The command that runs this page in a terminal of its own, outside Claude Code."""
    call = f'"{sys.executable}" -X utf8 "{SCRIPT}" --root "{root}" {view}'
    return f"& {call}" if windows else call


def open_window(root: Path, view: str = VIEWS[0], windows: bool = os.name == "nt") -> dict:
    """Start the page in a console window of its own, which Claude Code does not stop.

    Only Windows can open one the same way everywhere; elsewhere the caller runs it.
    """
    _named(root, view)
    if windows:
        command = [sys.executable, "-X", "utf8", str(SCRIPT), "--root", str(root)]
        subprocess.Popen([*command, view, "--browser"], creationflags=NEW_CONSOLE)
    return {"window": windows, "own_window": own_window(root, view, windows)}


def serve(root: Path, port: int = 0, browser: bool = False, view: str = VIEWS[0]) -> None:
    """Say where the page is, then serve until interrupted.

    One JSON line for Claude; with browser, words for a person, and the page opens.
    """
    name = _named(root, view)
    server = BoardServer(root, port, view)
    if browser:
        print(WINDOW_TEXT.format(name=name, url=server.url), flush=True)
        webbrowser.open(server.url)
    else:
        print(json.dumps({"url": server.url, "own_window": own_window(root, view)}), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()

"""factoryctl board: watch this app's factory jobs live in a browser, and answer them.

It listens on 127.0.0.1 only, behind a random token in the URL. It decides
nothing: it reads the job files, and its buttons call the same job functions as
`factoryctl resume`, `revise`, `note` and `abandon`.
"""

import hmac
import json
import os
import secrets
import sys
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import cast
from urllib.parse import parse_qs, urlparse

from factory import config, floor, record
from factory import job as job_mod

STATIC = Path(__file__).resolve().parent.parent / "board"
FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/board.js": ("board.js", "text/javascript; charset=utf-8"),
    "/board.css": ("board.css", "text/css; charset=utf-8"),
}
# The page's own code and style hold nothing about the app: no token needed.
PUBLIC = ("/board.js", "/board.css")
ACTIONS = {
    "resume": job_mod.resume,
    "revise": job_mod.revise,
    "note": job_mod.note,
    "abandon": job_mod.abandon,
}
SHOWN = ("id", "title", "stage", "queue", "status", "blocked_reason", "gate_failures")
SHOWN += ("review_round", "branch", "layers", "notes", "plan_review", "change_review")
TAIL, TAIL_BYTES = 40, 64 * 1024
POLL_SECONDS, HEARTBEAT_SECONDS = 0.5, 15.0
LOCAL_HOSTS = ("127.0.0.1", "localhost")


def tail(path: Path, count: int = TAIL) -> list[str]:
    """The last lines of a text file, or none if it does not exist yet.

    Reads only the file's end: a gate log grows to many megabytes while it is watched.
    """
    if not path.exists():
        return []
    with path.open("rb") as file:
        start = max(0, file.seek(0, os.SEEK_END) - TAIL_BYTES)
        file.seek(start)
        lines = file.read().decode("utf-8", errors="replace").splitlines()
    return lines[1 if start else 0 :][-count:]


def activity(root: Path, job_id: str) -> list[dict]:
    """The job's latest tool calls, as the guard hook recorded them."""
    found = []
    for line in tail(record.job_dir(root, job_id) / "activity.jsonl"):
        try:
            found.append(json.loads(line))
        except ValueError:
            continue
    return found


def gate_log(root: Path, job: dict) -> dict | None:
    """The end of the newest check log, while the job is at the gate."""
    if job["stage"] != "gate":
        return None
    logs = sorted(
        record.job_dir(root, job["id"]).glob("gate-*/check-*.log"),
        key=lambda path: path.stat().st_mtime_ns,
    )
    if not logs:
        return None
    return {"path": logs[-1].relative_to(root).as_posix(), "lines": tail(logs[-1])}


def view(root: Path, job: dict, app: config.AppConfig) -> dict:
    """What the board shows of one job."""
    return {
        **{key: job.get(key) for key in SHOWN},
        "limits": {"gate": app.max_gate_failures, "review": app.max_review_rounds},
        "events": job["events"][-TAIL:],
        "activity": activity(root, job["id"]),
        "gate_log": gate_log(root, job),
    }


def state(root: Path) -> dict:
    """Every job in the app, newest first."""
    app = config.load(root)
    return {"app": app.name, "jobs": [view(root, job, app) for job in job_mod.list_jobs(root)]}


def version(root: Path) -> tuple:
    """Changes whenever a file the board shows changes."""
    jobs = root / record.JOBS_DIR
    found = []
    for pattern in ("*/job.json", "*/activity.jsonl", "*/gate-*/check-*.log"):
        for path in jobs.glob(pattern):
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

    def __init__(self, root: Path, port: int) -> None:
        super().__init__(("127.0.0.1", port), Handler)
        self.root = root
        self.token = secrets.token_urlsafe(18)

    @property
    def url(self) -> str:
        """The address to open, token included."""
        return f"http://127.0.0.1:{self.server_port}/?token={self.token}"


class Handler(BaseHTTPRequestHandler):
    """GET: the page, the floor, state and the event stream. POST: the buttons."""

    @property
    def board(self) -> BoardServer:
        """The server that holds the app root and the token."""
        return cast(BoardServer, self.server)

    def do_GET(self) -> None:
        url = urlparse(self.path)
        token = parse_qs(url.query).get("token", [""])[0]
        if not self._trusted(token, public=url.path in PUBLIC):
            return
        if url.path in FILES:
            name, kind = FILES[url.path]
            self._send((STATIC / name).read_bytes(), kind)
        elif url.path == "/floor.svg":
            self._send(floor.factory_floor(live=True).encode(), "image/svg+xml")
        elif url.path == "/api/layout":
            self._json(floor.anchors())
        elif url.path == "/api/state":
            self._json(state(self.board.root))
        elif url.path == "/api/events":
            self._stream()
        else:
            self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        """/api/jobs/<id>/<action> with {"text": ...}; the token must come in a header."""
        if not self._trusted(self.headers.get("X-Factory-Token", "")):
            return
        parts = urlparse(self.path).path.strip("/").split("/")
        if len(parts) != 4 or parts[:2] != ["api", "jobs"]:
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        length = int(self.headers.get("Content-Length") or 0)
        try:
            text = str(json.loads(self.rfile.read(length) or b"{}").get("text", ""))
            self._json(act(self.board.root, parts[2], parts[3], text))
        except (ValueError, record.JobError, FileNotFoundError) as error:
            self._json({"error": str(error)}, HTTPStatus.CONFLICT)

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

    def _stream(self) -> None:
        """Server-sent events: the whole state each time a job file changes."""
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        last, quiet = None, 0.0
        try:
            while True:
                current = version(self.board.root)
                if current != last:
                    payload = json.dumps(state(self.board.root), default=str)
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


def own_window(root: Path, windows: bool = os.name == "nt") -> str:
    """The command that runs this board in a terminal of its own, outside Claude Code."""
    script = STATIC.parent / "factoryctl.py"
    call = f'"{sys.executable}" -X utf8 "{script}" --root "{root}" board'
    return f"& {call}" if windows else call


def serve(root: Path, port: int = 0) -> None:
    """Print the URL as one JSON line, then serve until interrupted."""
    config.load(root)
    server = BoardServer(root, port)
    print(json.dumps({"url": server.url, "own_window": own_window(root)}), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()

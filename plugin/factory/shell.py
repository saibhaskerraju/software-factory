"""Which files a shell command reads and which it writes, for the guard hook.

A shell command cannot be parsed exactly, so this errs on the side of a write:
anything it cannot follow (unbalanced quotes, code run by an interpreter,
`git checkout`, `patch`) counts every path-like word as written. What it can
follow it reads precisely, so `pytest ... 2>&1`, `git commit -m "<a@b>"` or a
heredoc fed to `cat` do not look like writes to the files they mention.
"""

import posixpath
import re
import shlex

PATH_TOKEN = re.compile(r"[\w.@~-]*/[\w./@~*?-]*|[\w@~-]+\.[\w]+")
# Coarse test, kept for what is not parsed: anything that could change a file.
WRITE_SHAPED = re.compile(
    r">|\btee\b|\bsed\b[^|;&]*\s-[a-zA-Z]*i|\bcp\b|\bmv\b|\brm\b|\bdd\b|\btruncate\b"
    r"|\binstall\b|\bpatch\b|\bgit\s+(apply|checkout|restore|clean)\b"
    r"|\bopen\([^)]*[\"'][wa]"
)
HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1")
INTERPRETERS = ("python", "python3", "sh", "bash", "zsh", "node", "ruby", "perl", "uv")
TASK = ("task", "go-task", "task.exe")
REDIRECTS = (">", ">>", ">|", "&>", "&>>")
SEPARATORS = (";", "&&", "||", "|", "&", "(", ")", ";;")
HARMLESS_TARGETS = ("/dev/null", "/dev/stdout", "/dev/stderr")
COARSE_COMMANDS = ("patch",)
COARSE_GIT = ("apply", "checkout", "restore", "clean")


def path_words(text: str) -> list[str]:
    """Every path-like word in some shell text."""
    found = {token.strip("'\"") for token in PATH_TOKEN.findall(text)}
    return sorted(token for token in found if token.strip("./"))


def coarse(text: str) -> list[tuple[str, bool]]:
    """Every path in text, all written if anything in it looks like a write."""
    write = WRITE_SHAPED.search(text) is not None
    return [(path, write) for path in path_words(text)]


def split_heredocs(command: str) -> tuple[str, list[tuple[str, str]]]:
    """The command without heredoc bodies, and each body with the line that feeds it."""
    lines, kept, bodies = command.split("\n"), [], []
    index = 0
    while index < len(lines):
        line = lines[index]
        kept.append(line)
        index += 1
        for match in HEREDOC.finditer(line):
            body = []
            while index < len(lines) and lines[index].strip() != match.group(2):
                body.append(lines[index])
                index += 1
            index += 1
            bodies.append((line, "\n".join(body)))
    return "\n".join(kept), bodies


def unquoted_newlines_end_commands(text: str) -> str:
    """Newlines outside quotes separate commands; inside quotes they are text."""
    out, quote, escaped = [], "", False
    for char in text:
        if escaped:
            escaped = False
        elif char == "\\" and quote != "'":
            escaped = True
        elif quote:
            quote = "" if char == quote else quote
        elif char in "'\"":
            quote = char
        elif char == "\n":
            char = " ; "
        out.append(char)
    return "".join(out)


def tokens(text: str) -> list[str] | None:
    """Shell words and operators, or None when the text does not parse."""
    lexer = shlex.shlex(text, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    lexer.commenters = ""
    try:
        return list(lexer)
    except ValueError:
        return None


def segments(words: list[str]) -> list[list[str]]:
    """Simple commands, split at ; && || | & and parentheses."""
    found, current = [], []
    for word in words:
        if word in SEPARATORS:
            found.append(current)
            current = []
        else:
            current.append(word)
    found.append(current)
    return [segment for segment in found if segment]


def redirect_targets(segment: list[str]) -> tuple[list[str], list[str]]:
    """Files written by redirection, and the words left once redirections are removed."""
    targets, rest, skip = [], [], False
    for i, word in enumerate(segment):
        if skip:
            skip = False
            continue
        if word in REDIRECTS and i + 1 < len(segment):
            skip = True
            target = segment[i + 1]
            if target not in HARMLESS_TARGETS and not target.startswith("&"):
                targets.append(target)
            continue
        if word in (">&", "<", "<<", "<<-", "<<<") and i + 1 < len(segment):
            skip = True
            continue
        if word.isdigit() and i + 1 < len(segment) and segment[i + 1] in (*REDIRECTS, ">&"):
            continue
        rest.append(word)
    return targets, rest


def command_word(words: list[str]) -> tuple[str, list[str]]:
    """The program a simple command runs, and its arguments."""
    while words and ("=" in words[0] and not words[0].startswith("-") or words[0] in ("env",)):
        words = words[1:]
    if not words:
        return "", []
    return words[0].rsplit("/", 1)[-1], words[1:]


def operands(args: list[str]) -> list[str]:
    """Arguments that are not options."""
    return [arg for arg in args if not arg.startswith("-")]


def sed_files(args: list[str]) -> list[str]:
    """The files `sed -i` edits: its operands after the script, unless -e/-f gave it."""
    if not any(arg.startswith("-i") or arg.startswith("--in-place") for arg in args):
        return []
    files = operands(args)
    scripted = any(arg in ("-e", "-f") or arg.startswith("--expression") for arg in args)
    return files if scripted else files[1:]


def written_by(program: str, args: list[str]) -> list[str] | None:
    """The files a simple command writes; None when it cannot be followed."""
    if program == "git" and args and args[0] in COARSE_GIT or program in COARSE_COMMANDS:
        return None
    if program in INTERPRETERS and "-c" in args:
        code = " ".join(args)
        return None if WRITE_SHAPED.search(code) else []
    if program in ("tee", "rm", "rmdir", "truncate", "mv"):
        return operands(args)
    if program in ("cp", "install"):
        return operands(args)[-1:]
    if program == "sed":
        return sed_files(args)
    if program == "dd":
        return [arg[3:] for arg in args if arg.startswith("of=")]
    return []


def segment_targets(segment: list[str], folder: str) -> list[tuple[str, bool]] | None:
    """Paths one simple command touches, from folder; None to fall back to the coarse test."""
    redirected, rest = redirect_targets(segment)
    program, args = command_word(rest)
    written = written_by(program, args)
    if written is None:
        return None
    found = [(path, False) for arg in args for path in path_words(arg)]
    found += [(target, True) for target in [*redirected, *written] if target.strip("./")]
    return [(within(folder, path), write) for path, write in found]


def within(folder: str, path: str) -> str:
    """A path as seen from the command's starting folder, after any `cd`."""
    if not folder or path.startswith(("/", "~", "$")):
        return path
    return posixpath.normpath(posixpath.join(folder, path))


def moved_to(folder: str, segment: list[str]) -> str:
    """The folder after this command: changed by `cd <dir>`, else the same."""
    program, args = command_word(segment)
    places = operands(args)
    if program != "cd" or len(places) != 1:
        return folder
    return within(folder, places[0])


def heredoc_targets(feeder: str, body: str) -> list[tuple[str, bool]]:
    """A heredoc's body: code for an interpreter is checked coarsely; data is ignored."""
    words = tokens(feeder) or []
    programs = {command_word(segment)[0] for segment in segments(words)}
    return coarse(body) if programs & set(INTERPRETERS) else []


def runs_task(command: str, name: re.Pattern[str]) -> bool:
    """True when a command runs a Taskfile task whose name matches, also through a wrapper."""
    text, bodies = split_heredocs(command.replace("\\\n", " "))
    words = tokens(unquoted_newlines_end_commands(text))
    if words is None:
        return _mentions_task(command, name)
    if any(_segment_runs_task(segment, name) for segment in segments(words)):
        return True
    return any(
        _mentions_task(body, name)
        for feeder, body in bodies
        if {command_word(part)[0] for part in segments(tokens(feeder) or [])} & set(INTERPRETERS)
    )


def _segment_runs_task(segment: list[str], name: re.Pattern[str]) -> bool:
    """`task <name>`, `timeout 9 task <name>`, or code that an interpreter gets with -c."""
    for index, word in enumerate(segment):
        if word.rsplit("/", 1)[-1] in TASK and any(map(name.match, segment[index + 1 :])):
            return True
    code = {"-c", "-lc", "eval"} & set(segment)
    return bool(code) and _mentions_task(" ".join(segment), name)


def _mentions_task(text: str, name: re.Pattern[str]) -> bool:
    words = re.split(r"[\s'\"(),;\[\]&|]+", text)
    return bool(set(TASK) & set(words)) and any(map(name.match, words))


def touched(command: str) -> list[tuple[str, bool]]:
    """Each path a shell command touches, and whether it may write it."""
    text, bodies = split_heredocs(command.replace("\\\n", " "))
    words = tokens(unquoted_newlines_end_commands(text))
    if words is None:
        return coarse(command)
    found: list[tuple[str, bool]] = []
    folder = ""
    for segment in segments(words):
        paths = segment_targets(segment, folder)
        found += coarse(" ".join(segment)) if paths is None else paths
        folder = moved_to(folder, segment)
    for feeder, body in bodies:
        found += heredoc_targets(feeder, body)
    return found

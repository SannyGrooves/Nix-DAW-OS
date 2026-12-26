"""The person's own NixOS settings: payload/custom.nix.

Such a file can do anything on DAW-OS. One that came with a settings zip can be from anyone, so it
stays off until the person has seen it and allowed it."""
import hashlib
import json
import os
from pathlib import Path

import rules

NAME = "custom.nix"
LIMIT = 200_000


def path(project):
    return Path(project) / "payload" / NAME


def read(project):
    try:
        return path(project).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def checked(data):
    """The text of a file from outside, or Refused."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = "\0"
    if "\0" in text:
        raise rules.Refused({"custom": "this is not a text file"})
    if len(data) > LIMIT:
        raise rules.Refused({"custom": "larger than 200 kB"})
    return text.replace("\r\n", "\n")


def _write(file, text):
    file.parent.mkdir(parents=True, exist_ok=True)
    temporary = file.with_name(f".{file.name}.part")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, file)


# In the folder of the history, because an update and a removal of the builder keep that.
def _list(project):
    return Path(project) / ".studio" / "history" / "not-allowed.json"


def _waiting(project):
    try:
        found = json.loads(_list(project).read_text())
        return found if isinstance(found, list) else []
    except (OSError, ValueError):
        return []


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def from_others(project):
    """Whether the file came with someone's settings and was not allowed yet."""
    return digest(read(project)) in _waiting(project)


def mark(project, text):
    if digest(text) not in _waiting(project):
        _write(_list(project), json.dumps([*_waiting(project), digest(text)]))


def write(project, text):
    """Save the text. An empty one removes the file. Changing a file of someone else does not allow it."""
    waiting = from_others(project)
    if not text.strip():
        path(project).unlink(missing_ok=True)
        return
    text = text.rstrip("\n") + "\n"
    if waiting:
        mark(project, text)
    _write(path(project), text)


def allow(project, seen):
    """`seen` is the checksum of the text on the page, so that another text is never allowed by mistake."""
    now = digest(read(project))
    if seen != now:
        raise rules.Refused({"custom": "the file changed. Load the page again and read it first"})
    _write(_list(project), json.dumps([d for d in _waiting(project) if d != now]))


def problem(project):
    """Why the file cannot be used now, or None."""
    if not path(project).is_file():
        return "there are no settings of your own yet"
    if from_others(project):
        return "these settings came from someone else. Read them and allow them first"
    return None


def state(project):
    text = read(project)
    return {"text": text, "sha256": digest(text), "fromOthers": from_others(project)}

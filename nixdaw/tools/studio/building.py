"""How this PC builds: how hard it may work, and a cache of your own for what the cache of NixOS does not have.

This belongs to one PC and not to the ISO, so it is in .studio/ and not in profile.json. A key for
uploading to a cache never comes here: only the public one, which Nix needs to trust what it downloads."""
import json
import os
from pathlib import Path

import rules

DEFAULTS = {"cache": "", "key": "", "jobs": 0, "cores": 0}  # 0: what Nix chooses itself
RULES = {
    "cache": rules.text(r"(https://[A-Za-z0-9.-]+(:[0-9]{1,5})?(/[A-Za-z0-9._~/-]{0,150})?)?", "empty, or an address that starts with https://"),
    "key": rules.text(r"([A-Za-z0-9][A-Za-z0-9._-]{0,99}:[A-Za-z0-9+/]{43}=)?", "the public key of the cache, such as name-1:AbC...="),
    "jobs": rules.number(0, 64),
    "cores": rules.number(0, 256),
}


def path(project):
    # In the folder of the history, because an update and a removal of the builder keep that.
    return Path(project) / ".studio" / "history" / "building.json"


def read(project):
    try:
        found = json.loads(path(project).read_text())
    except (OSError, ValueError):
        return dict(DEFAULTS)
    return {**DEFAULTS, **{k: v for k, v in found.items() if k in RULES and not RULES[k](v)}} if isinstance(found, dict) else dict(DEFAULTS)


def write(project, wanted):
    if not isinstance(wanted, dict) or set(wanted) - set(RULES):
        raise rules.Refused({"building": "not settings for building"})
    data = {**read(project), **wanted}
    errors = {f"building.{key}": problem for key, value in data.items() if (problem := RULES[key](value))}
    if not errors and bool(data["cache"]) != bool(data["key"]):
        missing = "key" if data["cache"] else "cache"
        errors[f"building.{missing}"] = "a cache needs both its address and its public key"
    if errors:
        raise rules.Refused(errors)
    file = path(project)
    file.parent.mkdir(parents=True, exist_ok=True)
    part = file.with_name("building.part")
    part.write_text(json.dumps(data, indent=2) + "\n")
    os.replace(part, file)


def options(project):
    """The same as arguments for `nix build`."""
    data = read(project)
    found = []
    if data["cache"]:
        found += ["--option", "extra-substituters", data["cache"], "--option", "extra-trusted-public-keys", data["key"]]
    if data["jobs"]:
        found += ["--max-jobs", str(data["jobs"])]
    if data["cores"]:
        found += ["--cores", str(data["cores"])]
    return found

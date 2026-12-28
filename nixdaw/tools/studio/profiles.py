"""Saved settings with a name: profiles/NAME.json. Several editions of one system, side by side.

A profile holds settings only. Pictures, programs, plug-ins and custom.nix are shared by all of them."""
import datetime
import json
import os
import re
from pathlib import Path

import custom
import history
import rules

NAME = r"[A-Za-z0-9]([A-Za-z0-9 ._-]{0,46}[A-Za-z0-9_-])?"
PICTURES = ("logo", "wallpaper", "bootImage")
MOST = 100


def folder(project):
    return Path(project) / "profiles"


def names(project):
    if not folder(project).is_dir():
        return []
    return sorted((p.stem for p in folder(project).glob("*.json") if p.is_file() and re.fullmatch(NAME, p.stem)), key=str.lower)


def find(project, name):
    if not isinstance(name, str) or name not in names(project):
        raise rules.Refused({"profile": "there is no such profile"})
    return folder(project) / f"{name}.json"


def new(project, name, but=None):
    """The file for a new name. `but` is the profile that gets the name."""
    if not isinstance(name, str) or not re.fullmatch(NAME, name):
        raise rules.Refused({"profile": "a name of at most 48 letters, digits, spaces, . _ or -, that starts with a letter or a digit"})
    # Windows sees Studio.json and studio.json as one file.
    if any(name.lower() == other.lower() for other in names(project) if other != but):
        raise rules.Refused({"profile": "there is a profile with that name already"})
    return folder(project) / f"{name}.json"


def current(project):
    return json.loads((Path(project) / "profile.json").read_text())


def alone(profile):
    """The settings without what all profiles share."""
    kept = {key: value for key, value in rules.complete(profile).items() if key not in ("apps", "plugins", "pluginFolders")}
    kept["branding"] = {key: value for key, value in kept["branding"].items() if key not in PICTURES}
    return kept


def entries(project):
    now, found = alone(current(project)), []
    for name in names(project):
        file = folder(project) / f"{name}.json"
        try:
            saved = json.loads(file.read_text())
            good = not rules.values(saved)
        except (OSError, ValueError):
            saved, good = {}, False
        done = rules.complete(saved) if good else {}
        found.append({
            "name": name, "good": good, "same": good and alone(saved) == now,
            "when": datetime.datetime.fromtimestamp(file.stat().st_mtime).astimezone().isoformat(timespec="seconds"),
            **({"desktop": done["desktop"], "kernel": done["kernel"], "title": done["branding"]["name"]} if good else {}),
        })
    return found


def save(project, name, replace=False):
    if replace is True and name in names(project):
        file = find(project, name)
    else:
        file = new(project, name)
        if len(names(project)) >= MOST:
            raise rules.Refused({"profile": f"at most {MOST} profiles"})
    file.parent.mkdir(exist_ok=True)
    temporary = file.with_name(".studio-profile")
    temporary.write_text(json.dumps(alone(current(project)), indent=2, ensure_ascii=False) + "\n")
    os.replace(temporary, file)


def read(project, name):
    """The settings of a profile, together with the pictures and programs that are here now."""
    try:
        saved = json.loads(find(project, name).read_text())
    except (OSError, ValueError):
        raise rules.Refused({"profile": "this profile cannot be read"})
    errors = rules.values(saved)
    if errors:
        raise rules.Refused(errors)
    now = current(project)
    done = alone(saved)
    done.update({key: now[key] for key in ("apps", "plugins", "pluginFolders") if key in now})
    done["branding"].update({key: now["branding"][key] for key in PICTURES if key in now.get("branding", {})})
    mine = rules.complete(now)["icons"]
    if done["icons"]["set"] == "import" and done["icons"]["sha256"] != mine["sha256"]:
        done["icons"] = mine  # the imported icons are no longer the ones of this profile
    if done["customModule"] and custom.problem(project):
        done["customModule"] = ""
    return done


def use(project, name):
    """The new content of profile.json. The settings of now go into the history first."""
    done = read(project, name)
    history.add(project, "before profile", {})
    return done


def reset(project):
    """The new content of profile.json: the settings of a new builder. Those of now go into the history first.

    What was added as a file stays, but not an entry without its file: that would stop the next build too."""
    now, root = current(project), Path(project)
    done = json.loads(json.dumps(rules.START))
    done["apps"] = [app for app in now.get("apps", []) if (root / "payload" / app["file"]).is_file()]
    done["plugins"] = [p for p in now.get("plugins", []) if (root / "payload/plugins" / p["file"]).is_file()]
    done["pluginFolders"] = [p for p in now.get("pluginFolders", []) if (root / "payload/plugins" / p["file"]).is_dir()]
    done["iso"]["files"] = [name for name in now.get("iso", {}).get("files", []) if (root / "payload/files" / name).is_file()]
    pictures = {key: now.get("branding", {}).get(key) for key in PICTURES}
    done["branding"].update({key: name for key, name in pictures.items() if name and (root / "branding" / name).is_file()})
    icons = now.get("icons", {})  # so that imported icons can be chosen again without the zip
    done["icons"].update({key: icons[key] for key in ("theme", "sha256") if key in icons})
    errors = rules.validate(done)
    if errors:
        raise rules.Refused(errors)
    history.add(project, "before reset", {})
    return done


def rename(project, name, to):
    file = find(project, name)
    file.rename(new(project, to, but=name))


def remove(project, name):
    find(project, name).unlink()

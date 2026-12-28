"""Export and import the person's own settings as one zip: profile.json, branding/ and payload/.

A custom.nix from a zip is never switched on here: see custom.py.

The installers of plug-ins and the VST folders (payload/plugins/) are not in it."""
import hashlib
import io
import json
import re
import zipfile
from pathlib import Path

import custom
import icons
import rules

ICONS = "payload/icons/icons.zip"
OWN = "payload/" + custom.NAME
LIMIT = 2 * 1024 ** 3  # unpacked
MEMBER = re.compile(r"profile\.json|branding/(logo\.(png|svg)|(wallpaper|bootImage)\.(png|jpg))|payload/icons/icons\.zip|payload/custom\.nix|payload/files/" + rules.ISO_FILE + "|payload/" + rules.APP_FILE)


def pack(project, out):
    project = Path(project)
    profile = json.loads((project / "profile.json").read_text())
    wanted = ["branding/" + profile["branding"][k] for k in ("logo", "wallpaper", "bootImage") if profile.get("branding", {}).get(k)]
    wanted += ["payload/" + app["file"] for app in profile.get("apps", [])]
    wanted += ["payload/files/" + name for name in profile.get("iso", {}).get("files", [])]
    if profile.get("icons", {}).get("set") == "import":
        wanted.append(ICONS)
    if profile.get("customModule"):
        wanted.append(OWN)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        # Plug-in installers stay out: gigabytes, and mostly not yours to pass on.
        profile.pop("plugins", None)
        profile.pop("pluginFolders", None)
        archive.writestr("profile.json", json.dumps(profile, indent=2, ensure_ascii=False) + "\n")
        for name in wanted:
            if (project / name).is_file():
                archive.write(project / name, name)


def unpack(project, source, sniff):
    """Check everything first, then write. A bad file changes nothing."""
    project = Path(project)
    try:
        archive = zipfile.ZipFile(source)
    except zipfile.BadZipFile:
        raise rules.Refused({"file": "this is not a zip file"})
    with archive:
        members = [m for m in archive.infolist() if not m.is_dir()]
        names = [m.filename for m in members]
        bad = [n for n in names if not MEMBER.fullmatch(n)]
        links = [m.filename for m in members if (m.external_attr >> 16) & 0o170000 == 0o120000]
        if bad or links:
            raise rules.Refused({"file": f"it holds something that does not belong there: {(bad + links)[0][:80]}"})
        if len(set(n.lower() for n in names)) != len(names):
            raise rules.Refused({"file": "it holds the same file twice"})
        if sum(m.file_size for m in members) > LIMIT:
            raise rules.Refused({"file": "larger than 2 GB when unpacked"})
        if "profile.json" not in names:
            raise rules.Refused({"file": "there is no profile.json in it"})
        try:
            if archive.testzip():
                raise rules.Refused({"file": "the zip file is damaged"})
            profile = json.loads(archive.read("profile.json"))
        except (ValueError, zipfile.BadZipFile, RuntimeError):
            raise rules.Refused({"file": "its profile.json cannot be read"})
        errors = rules.values(profile)
        if errors:
            raise rules.Refused(errors)
        profile.pop("plugins", None)
        profile.pop("pluginFolders", None)
        needed = {"payload/" + app["file"] for app in profile.get("apps", [])}
        needed |= {"payload/files/" + name for name in profile.get("iso", {}).get("files", [])}
        needed |= {"branding/" + profile["branding"][k] for k in ("logo", "wallpaper", "bootImage") if profile.get("branding", {}).get(k)}
        if profile.get("icons", {}).get("set") == "import":
            needed.add(ICONS)
        if profile.get("customModule"):
            needed.add(OWN)
        if needed - set(names):
            raise rules.Refused({"file": "a file the settings need is missing: " + sorted(needed - set(names))[0]})
        own = None
        for name in needed:
            if name == OWN:
                if archive.getinfo(name).file_size > custom.LIMIT:
                    raise rules.Refused({"file": "its custom.nix is larger than 200 kB"})
                own = custom.checked(archive.read(name))
                continue
            with archive.open(name) as member:
                start = member.read(4096)
            if name == ICONS:
                # The zip can come from anyone, so its icons get the same check as a new import.
                with archive.open(name) as member:
                    packed, themes, _ = icons.tidy(io.BytesIO(member.read()), profile["icons"]["theme"])
                if profile["icons"]["theme"] not in themes:
                    raise rules.Refused({"file": "its icons do not fit its settings"})
                profile["icons"]["sha256"] = hashlib.sha256(packed).hexdigest()
                continue
            if re.fullmatch("payload/" + rules.APP_FILE, name) and not start.startswith(b"MZ"):
                raise rules.Refused({"file": f"{name} is not a Windows program"})
            if name.startswith("branding/") and sniff(start) != name.rsplit(".", 1)[1]:
                raise rules.Refused({"file": f"{name} is not that kind of picture"})
        if own is not None:
            # Anyone can have written it, and it can do anything on DAW-OS.
            custom.mark(project, own)
            custom.path(project).parent.mkdir(parents=True, exist_ok=True)
            custom.path(project).write_text(own, encoding="utf-8")
            profile["customModule"] = ""
        for name in sorted(needed - {OWN}):
            target = project / name
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = target.with_name(f".{target.name}.part")
            with archive.open(name) if name != ICONS else io.BytesIO(packed) as member, open(temporary, "wb") as out:
                while chunk := member.read(1 << 20):
                    out.write(chunk)
            temporary.replace(target)
    return profile

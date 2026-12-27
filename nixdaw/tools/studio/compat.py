"""Which settings do not go together, with advice: what to switch off or remove before a build.

rules.py says which values are allowed at all. This file looks at allowed settings that stop a build
halfway ("stop"), or that build but do not do what you expect ("advice"). `quick` needs no Nix, so the
page shows it at once. `deep` asks NixOS about every chosen package, which takes a few seconds.

A finding is {"id", "level", "title", "text", "page", "fixes"}. A fix is {"label", "changes"}, and a
change is ["set", path, value], ["remove", path, value] or ["add", path, value]: small steps, so that
an older finding never puts back what was changed since.
"""
import json
import re
import subprocess
from pathlib import Path

import building
import rules

REGIONS = json.loads((Path(__file__).resolve().parents[2] / "lib" / "regions.json").read_text())
LANGUAGES, KEYBOARDS = set(REGIONS["languages"]), REGIONS["keyboards"]
CACHE = "https://cache.nixos.org"
NIX = ["nix", "--extra-experimental-features", "nix-command flakes", "--no-warn-dirty"]

LISTS = {"audio.daws": "music programs", "audio.plugins": "plug-ins", "packages": "other programs"}
KERNELS = {"default": "standard", "latest": "newest", "zen": "Zen", "realtime": "realtime"}

# The .desktop names the page suggests: (title, packages that bring it, (desktop, its own program)).
PROGRAMS = {
    "org.gnome.Decibels": ("Audio Player", ["decibels"], ("gnome", "decibels")),
    "org.gnome.Showtime": ("Video Player", ["showtime"], ("gnome", "showtime")),
    "org.kde.elisa": ("Elisa", ["kdePackages.elisa"], ("plasma", "elisa")),
    "org.xfce.Parole": ("Parole", ["parole"], ("xfce", "parole")),
    "org.audacityteam.Audacity": ("Audacity", ["audacity"], None),
    "org.musescore.MuseScore": ("MuseScore", ["musescore"], None),
    "org.hydrogenmusic.Hydrogen": ("Hydrogen", ["hydrogen"], None),
    "org.mixxx.Mixxx": ("Mixxx", ["mixxx"], None),
    "ardour9": ("Ardour", ["ardour"], None),
    "lmms": ("LMMS", ["lmms"], None),
    "mpv": ("mpv", ["mpv"], None),
    "vlc": ("VLC", ["vlc"], None),
}
KINDS = {"audio": "sound files", "midi": "MIDI files", "video": "videos", "web": "web pages"}

# Drivers that must not be blocked, and what stops without them.
NEEDED = {
    **dict.fromkeys(("usb_storage", "uas", "xhci_hcd", "xhci_pci", "ehci_hcd", "ehci_pci", "sd_mod"), "starting from a USB stick"),
    **dict.fromkeys(("loop", "overlay", "squashfs", "isofs"), "starting the ISO"),
    **dict.fromkeys(("snd", "snd_pcm", "snd_timer", "soundcore"), "all sound"),
    "snd_usb_audio": "USB sound cards",
    **dict.fromkeys(("usbhid", "hid_generic"), "USB keyboards and mice"),
}
# Lines in custom.nix that need proprietary programs, as in lib/recipes.json.
PROPRIETARY = {"programs.steam.enable": "Steam", "hardware.xone.enable": "the wireless adapter for Xbox controllers",
               "hardware.enableAllFirmware": "the firmware of every device"}


def finding(id, level, title, text, page, *fixes):
    return {"id": id, "level": level, "title": title, "text": text, "page": page, "fixes": [{"label": label, "changes": changes} for label, *changes in fixes]}


def get(profile, path):
    for part in path.split("."):
        profile = profile[part]
    return profile


def kernels(profile):
    """The kernels on the ISO: the main one, and those of other entries in the start menu."""
    return list(dict.fromkeys([profile["kernel"], *(entry.get("kernel", profile["kernel"]) for entry in profile["boot"]["entries"])]))


def with_kernel(profile, kernel):
    """The changes that take this kernel off the ISO."""
    changes = [["remove", "boot.entries", entry] for entry in profile["boot"]["entries"] if entry.get("kernel") == kernel]
    return ([["set", "kernel", "default"]] if profile["kernel"] == kernel else []) + changes


def own_settings(project):
    """The text of custom.nix without its comments, or "" when there is none."""
    try:
        text = (Path(project) / "payload" / "custom.nix").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    return re.sub(r"(^|\s)#[^\n]*", r"\1", text)


def language(profile):
    known = lambda code: code in LANGUAGES
    locale = profile["locale"]
    if not known(locale["language"]):
        word = locale["language"].split("_")[0]
        same = sorted(code for code in LANGUAGES if code.startswith(word + "_"))
        near = f"{word}_{word.upper()}" if f"{word}_{word.upper()}" in same else (same or ["en_US"])[0]
        yield finding("language", "stop", f"There is no language {locale['language']}", "NixOS stops the build at a language it does not know. Choose one from the list, such as en_US or nl_NL.",
                      "desktop", (f"Use {near}", ["set", "locale.language", near]))
    if locale["formats"] and not known(locale["formats"]):
        yield finding("formats", "stop", f"There is no country setting {locale['formats']}", "It is for dates, paper and money, and NixOS stops the build at one it does not know.",
                      "desktop", ("Use the same as the language", ["set", "locale.formats", ""]))
    for code in locale["more"]:
        if not known(code):
            yield finding(f"more-{code}", "stop", f"There is no language {code}", "It is in the list of more languages, and NixOS stops the build at one it does not know.",
                          "desktop", (f"Remove {code}", ["remove", "locale.more", code]))


def keyboard(profile):
    layout, _, variant = profile["locale"]["keyboard"].partition(":")
    if layout not in KEYBOARDS:
        yield finding("keyboard", "stop", f"There is no keyboard {layout}", "NixOS tries the keyboard during the build, and stops at one it does not know.",
                      "desktop", ("Use us", ["set", "locale.keyboard", "us"]))
    elif variant and variant not in KEYBOARDS[layout]:
        yield finding("keyboard", "stop", f"The keyboard {layout} has no variant {variant}", "NixOS tries the keyboard during the build, and stops at one it does not know.",
                      "desktop", (f"Use {layout}", ["set", "locale.keyboard", layout]))


def programs(profile):
    """What opens a file must be on the system: modules/choices.nix stops the build when it is not."""
    chosen = {name for path in LISTS for name in get(profile, path)}
    for kind, name in profile["defaultApps"].items():
        known = PROGRAMS.get(name)
        if not name or name == "firefox":
            continue
        clear = ("Use the desktop's own choice", ["set", f"defaultApps.{kind}", ""])
        if not known:
            yield finding(f"opens-{kind}", "advice", f"The builder does not know the program {name}", f"It has to open {KINDS[kind]}. When no program on the ISO has that name, the build stops near its end.",
                          "desktop", clear)
            continue
        title, packages, own = known
        if own and own[0] == profile["desktop"]:
            if own[1] in profile["desktopRemove"]:
                yield finding(f"opens-{kind}", "stop", f"{title} is left out, but it has to open {KINDS[kind]}", "The build stops near its end, because that program is not on the ISO.",
                              "desktop", (f"Keep {title}", ["remove", "desktopRemove", own[1]]), clear)
        elif not chosen & set(packages):
            yield finding(f"opens-{kind}", "stop", f"{title} is not on the ISO, but it has to open {KINDS[kind]}", "The build stops near its end, because that program is not on the ISO.",
                          "desktop", clear, (f"Add {title}", ["add", "packages", packages[0]]))
    for pin in profile["taskbar"]["pinned"]:
        title, packages, own = PROGRAMS.get(pin, (None, [], None))
        there = own and own[0] == profile["desktop"] and own[1] not in profile["desktopRemove"]
        if title and not there and not chosen & set(packages):
            yield finding(f"pin-{pin}", "advice", f"{title} is on the taskbar, but not on the ISO", "Its place on the taskbar stays empty.",
                          "desktop", ("Take it off the taskbar", ["remove", "taskbar.pinned", pin]), (f"Add {title}", ["add", "packages", packages[0]]))


def files(profile, project):
    """What is in the settings has to be there as a file too."""
    root = Path(project)
    for path, folder, page in (("apps", "payload", "windows"), ("plugins", "payload/plugins", "windows"), ("iso.files", "payload/files", "export")):
        if path == "plugins" and not profile["windows"]["enable"]:
            continue
        for item in get(profile, path):
            name = item if isinstance(item, str) else item["file"]
            if not (root / folder / name).is_file():
                yield finding(f"file-{path}-{name}", "stop", f"The file {name} is missing", "It is in your settings, so the build looks for it and stops. Add the file again, or remove it from the list.",
                              page, (f"Remove {name} from the list", ["remove", path, item]))
    for picture in ("logo", "wallpaper", "bootImage"):
        name = profile["branding"][picture]
        if name and not (root / "branding" / name).is_file():
            yield finding(f"picture-{picture}", "stop", f"The picture {name} is missing", "The build stops without it. Choose the picture again, or use the built-in one.",
                          "look", ("Use the built-in one", ["set", f"branding.{picture}", ""]))
    if profile["icons"]["set"] == "import" and not (root / "payload/icons/icons.zip").is_file():
        yield finding("icons", "stop", "The imported icons are missing", "The build stops without them. Import the zip again, or use the icons of DAW-OS.",
                      "look", ("Use the icons of DAW-OS", ["set", "icons.set", "daw-os-glass"]))


def own(profile, project):
    """Your own NixOS settings, next to the choices on the pages."""
    if not profile["customModule"]:
        return
    off = ("Turn your own settings off", ["set", "customModule", ""])
    text = own_settings(project)
    if not (Path(project) / "payload" / "custom.nix").is_file():
        yield finding("own-missing", "stop", "Your own NixOS settings are on, but there are none", "The file payload/custom.nix is missing, and the build stops without it.", "expert", off)
        return
    paid = [title for line, title in PROPRIETARY.items() if re.search(rf"{re.escape(line)}\s*=\s*(lib\.mkForce\s+)?true", text)]
    if paid and not profile["unfree"]:
        yield finding("own-unfree", "stop", "Your own NixOS settings need proprietary programs", f"NixOS refuses this while such programs are not allowed: {', '.join(paid)}.",
                      "expert", off, ("Allow proprietary programs", ["set", "unfree", True]))
    if re.search(r"hardware\.nvidia\.prime\b", text) and not any(rules.nvidia(profile, entry) for entry in (None, *profile["boot"]["entries"])):
        yield finding("own-prime", "advice", "Your own NixOS settings are for NVIDIA's driver, which is not chosen", "The lines about hardware.nvidia.prime then do nothing. Choose the driver on the page Graphics and devices, or remove those lines.",
                      "expert", off)
    if re.search(r"boot\.kernelPackages\b", text) and (len(kernels(profile)) > 1 or profile["kernel"] != "default"):
        yield finding("own-kernel", "advice", "The kernel is chosen in two places", "Your own NixOS settings name a kernel, and the builder has another one. Your own settings win, so other choices of a kernel do nothing.",
                      "expert", off)


def kernel(profile):
    used = kernels(profile)
    if "realtime" in used:
        yield finding("realtime", "advice", "The realtime kernel is compiled on this computer", "That takes an hour or more, and Intel i915 graphics do not work with it. The Zen kernel is ready-made, and also meant for sound.",
                      "kernel", *([("Use the Zen kernel", ["set", "kernel", "zen"])] if used == ["realtime"] else []), ("Do without the realtime kernel", *with_kernel(profile, "realtime")))
    others = [name for name in used if name != "default"]
    if others and "zfs" in profile["storage"]["filesystems"] and profile["storage"]["filesystems"] != rules.DEFAULTS["storage"]["filesystems"]:
        yield finding("zfs", "advice", "ZFS works with the standard kernel only", f"DAW-OS leaves ZFS out with another kernel: {', '.join(KERNELS[name] for name in others)}.",
                      "export", ("Leave ZFS out", ["remove", "storage.filesystems", "zfs"]))
    for name in profile["kernelSettings"]["blockModules"]:
        plain = name.replace("-", "_")
        remove = (f"Do not block {name}", ["remove", "kernelSettings.blockModules", name])
        if plain in NEEDED:
            yield finding(f"block-{name}", "advice", f"The driver {name} is blocked, but it is needed", f"Without it this can stop working: {NEEDED[plain]}.", "devices", remove)
        elif plain.startswith("nvidia") and any(rules.nvidia(profile, entry) for entry in (None, *profile["boot"]["entries"])):
            yield finding(f"block-{name}", "advice", f"NVIDIA's driver is chosen, and {name} is blocked", "The screen can stay black.", "devices", remove)


def sound(profile):
    if profile["audio"]["server"] != "jack2":
        return
    lost = [["set", "audio.modules", []]] if profile["audio"]["modules"] else []
    lost += [["set", "audio.jackByDefault", False]] if profile["audio"]["jackByDefault"] else []
    card = {key: value for key, value in rules.DEFAULTS["soundCard"].items() if key != "implicitFeedback" and profile["soundCard"][key] != value}
    lost += [["set", f"soundCard.{key}", value] for key, value in card.items()]
    if lost:
        yield finding("jack2", "advice", "Some sound settings need PipeWire", "With the JACK server jack2, these do nothing: the extra parts for sound, the settings for one sound card, and starting music programs with pw-jack.",
                      "audio", ("Use PipeWire", ["set", "audio.server", "pipewire"]), ("Switch those settings off", *lost))


def windows(profile):
    wine = profile["windows"]
    if not wine["enable"]:
        there = [["set", path, empty] for path, empty in (("apps", []), ("plugins", []), ("windows.parts", []), ("windows.manager", "")) if get(profile, path)]
        if there:
            yield finding("windows-off", "advice", "Windows programs are off, but some are chosen", "Your Windows programs, plug-in installers and Windows parts are not on the ISO while Windows programs are off.",
                          "windows", ("Turn Windows programs on", ["set", "windows.enable", True]))
        return
    if wine["wine"] in ("ableton", "cubase"):
        yield finding("wine", "advice", f"The Wine for {wine['wine'].capitalize()} is compiled on this computer", "The first build takes an hour or more, and needs much memory. The standard Wine is ready-made.",
                      "windows", ("Use the standard Wine", ["set", "windows.wine", "stable"]))


def look(profile):
    if profile["theme"]["glassEffect"] != "off" and profile["desktop"] != "plasma":
        yield finding("glass", "advice", "The glass effect works on KDE Plasma only", "On this desktop it does nothing.", "look", ("Turn the glass effect off", ["set", "theme.glassEffect", "off"]))


def smooth(profile):
    if not profile["smooth"]:
        return
    off = ("Leave Smooth out", ["set", "smooth", False])
    if profile["audio"]["server"] == "jack2":
        yield finding("smooth-jack2", "advice", "Smooth controls the sound through PipeWire", "With the JACK server jack2, its volume, outputs and audio buffer do nothing.",
                      "desktop", ("Use PipeWire", ["set", "audio.server", "pipewire"]), off)
    if any(rules.driver(profile, entry) == "nvidia-470" for entry in (None, *profile["boot"]["entries"])):
        yield finding("smooth-nvidia", "advice", "Smooth probably does not start with NVIDIA's oldest driver", "Version 470 lacks a part (GBM) that Smooth's desktop needs. Your usual desktop is not affected.", "desktop", off)


def memory():
    """How much memory this computer has, in GiB; None when that is unknown."""
    try:
        return int(re.search(r"MemTotal:\s+(\d+) kB", Path("/proc/meminfo").read_text())[1]) / 1024 ** 2
    except (OSError, TypeError):
        return None


def little_memory(profile, project):
    heavy = "realtime" in kernels(profile) or profile["windows"]["enable"] and profile["windows"]["wine"] in ("ableton", "cubase")
    room = memory()
    if heavy and room and room < 8 and not building.read(project)["cores"]:
        yield finding("memory", "advice", "This computer has little memory for such a build", f"It has {room:.0f} GiB, and your choices compile a large program. "
                      "When the build stops without a reason, set \"Processor cores for each part\" to 2 on the page Maintain.", "maintain")


def size(profile):
    if profile["iso"]["compression"] == "none":
        yield finding("unpacked", "advice", "The ISO is not packed", "It gets about three times as large, and can be too large for the stick. This is only for tests.", "export", ("Pack it quickly", ["set", "iso.compression", "fast"]))


def quick(project, profile=None):
    """What can be seen in the settings and the files. The ones that stop a build come first."""
    if profile is None:
        profile = json.loads((Path(project) / "profile.json").read_text())
    if rules.validate(profile):
        return []  # rules.py names those, and nothing starts with them
    profile = rules.complete(profile)
    found = [*language(profile), *keyboard(profile), *programs(profile), *files(profile, project), *own(profile, project), *kernel(profile),
             *sound(profile), *windows(profile), *look(profile), *smooth(profile), *size(profile), *little_memory(profile, project)]
    return sorted(found, key=lambda one: one["level"] != "stop")


WORDS = {
    "missing": ("There is no package named {name}", "NixOS stops the build at a name it does not know. Search for the right name under Linux programs."),
    "removed": ("The package {name} is gone", "NixOS renamed it or took it out, and stops the build at the old name. Search for another one under Linux programs."),
    "notPackage": ("{name} is a group, not one package", "NixOS stops the build here. Search for the full name under Linux programs."),
    "broken": ("The package {name} is broken in this NixOS", "NixOS knows that it cannot be built, and refuses it."),
    "insecure": ("The package {name} has known security problems", "NixOS refuses it for that reason."),
    "unsupported": ("The package {name} is not for this kind of computer", "NixOS refuses it for that reason."),
    "unfree": ("The package {name} needs proprietary programs", "It is proprietary itself or uses a part that is, and NixOS refuses it while such programs are not allowed."),
    "compiled": ("The package {name} is not ready-made", "NixOS has no finished version, so it is compiled on this computer. That can take long, or stop the build."),
}


def places(profile, name):
    """The changes that take a package out of the settings, and the page where it is."""
    changes = [["remove", path, name] for path in LISTS if name in get(profile, path)]
    if profile["windows"]["manager"] == name:
        changes.append(["set", "windows.manager", ""])
    return changes, "windows" if changes == [["set", "windows.manager", ""]] else "audio" if changes and changes[0][1].startswith("audio.") else "linux"


def from_answers(profile, answers, cached):
    """The findings in what NixOS says of lib/compat.nix. `cached`: is this path ready-made? None: unknown."""
    for name, answer in answers["packages"].items():
        state = answer["state"]
        if state == "ok":
            if not answer.get("path") or cached.get(answer["path"]) is not False:
                continue
            state = "compiled"
        title, text = WORDS[state]
        changes, page = places(profile, name)
        fixes = [(f"Remove {name}", *changes)] if changes else []
        if state == "unfree":
            fixes.append(("Allow proprietary programs", ["set", "unfree", True]))
        yield finding(f"package-{name}", "advice" if state == "compiled" else "stop", title.format(name=name), text, page, *fixes)
    broken = {}
    for used, drivers in answers["drivers"].items():
        for name, state in drivers.items():
            if state != "ok":
                broken.setdefault(name, []).append(used)
    for name, used in broken.items():
        yield finding(f"driver-{name}", "stop", f"The driver {name} does not go with this kernel", f"NixOS cannot build it for: {', '.join(KERNELS[k] for k in used)}.",
                      "devices", (f"Do without {name}", ["remove", "hardware.extraDrivers", name]))


def ready_made(paths):
    """{path: is it on cache.nixos.org?}. Without an answer, such as without internet: nothing."""
    if not paths:
        return {}
    try:
        done = subprocess.run([*NIX, "path-info", "--json", "--store", CACHE, *paths], capture_output=True, text=True, timeout=60)
        said = json.loads(done.stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return {}
    if not isinstance(said, dict):
        return {}
    # Newer versions of Nix leave the folder out of the names.
    return {path: said.get(path, said.get(path.rsplit("/", 1)[-1])) is not None for path in paths if path in said or path.rsplit("/", 1)[-1] in said}


def deep(project):
    """What only NixOS knows. Raises ValueError with its words when it gives no answer."""
    profile = rules.complete(json.loads((Path(project) / "profile.json").read_text()))
    done = subprocess.run([*NIX, "eval", "--json", ".#compatibility"], cwd=project, capture_output=True, text=True)
    try:
        answers = json.loads(done.stdout)
        paths = [answer["path"] for answer in answers["packages"].values() if answer.get("path")]
        found = list(from_answers(profile, answers, ready_made(paths)))
    except (ValueError, KeyError, TypeError, AttributeError):
        raise ValueError(done.stderr.strip() or "no answer") from None
    return sorted(found, key=lambda one: one["level"] != "stop")


def apply(profile, changes):
    """The settings after these changes. What is gone already is no problem."""
    profile = json.loads(json.dumps(rules.complete(profile)))
    for verb, path, value in changes:
        *way, last = path.split(".")
        part = get(profile, ".".join(way)) if way else profile
        if verb == "set":
            part[last] = value
        elif verb == "remove":
            part[last] = [item for item in part[last] if item != value]
        elif verb == "add" and value not in part[last]:
            part[last] = [*part[last], value]
    return profile

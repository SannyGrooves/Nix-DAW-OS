"""Which settings do not go together: what stops a build, what does not work, and what to do about it.

The research behind it is docs/incompatability-settings-table.md. Every row there that needs one has a
helper here with the same ID, and tests/test_table.py compares the two.

rules.py says which values are allowed at all. This file looks at settings together. `quick` needs no
Nix, so the page shows it at once. `deep` asks NixOS about every chosen package, which takes a few
seconds. A finding is {"id", "code", "level", "title", "text", "page", "about", "fixes"}:
  code    the ID in the table; `id` is that of one finding, because a list can have the same clash twice
  level   "stop" (NixOS refuses it), "broken" (it builds, but something you chose does not work) or
          "advice" (it works with limits, or nobody could try it). Only advice lets a build go on.
  about   the settings it is about

A fix is {"label", "when", "changes"}. A change is ["set", path, value], ["remove", path, value],
["add", path, value] or ["insert", path, value, place]: small steps, so that an older finding never puts
back what was changed since. `when` says whether the builder may do it without a question:
  "always"   this side can never work, whatever else is chosen
  "usual"    yes, unless it undoes what the person chose last
  "latest"   only to keep what the person chose last
  "ask"      never: it turns something on, or is a matter of taste
`settle` does those, and says what it did. `undo` puts one back, and then the builder asks from there on.
"""
import itertools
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
LEVELS = ("stop", "broken", "advice")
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
OWN_FILES = {"gnome": "nautilus", "plasma": "dolphin", "xfce": "thunar"}
FILE_MANAGERS = {"nautilus": "Files", "thunar": "Thunar"}
DESKTOPS = {"gnome": "GNOME", "plasma": "KDE Plasma", "xfce": "XFCE"}
KINDS = {"audio": "sound files", "midi": "MIDI files", "video": "videos", "web": "web pages"}

# Drivers that must not be blocked, and what stops without them.
NEEDED = {
    **dict.fromkeys(("usb_storage", "uas", "xhci_hcd", "xhci_pci", "ehci_hcd", "ehci_pci", "sd_mod"), "starting from a USB stick"),
    **dict.fromkeys(("loop", "overlay", "squashfs", "isofs"), "starting the ISO"),
    **dict.fromkeys(("snd", "snd_pcm", "snd_timer", "soundcore"), "all sound"),
    "snd_usb_audio": "USB sound cards",
    **dict.fromkeys(("usbhid", "hid_generic"), "USB keyboards and mice"),
}
# The names inside Linux of the drivers in lib/drivers.json.
MODULES = {"r8125": "r8125", "rtl8189es": "8189es", "rtl8189fs": "8189fs", "rtl88x2bu": "88x2bu"}
# Files for another Linux that hold a driver: NVIDIA, Mesa, AMD, a kernel or its parts.
DRIVER_FILE = re.compile(r"nvidia|cuda|amdgpu|radeon|rocm|mesa|libgl|libegl|libdrm|vulkan|xorg-video|dkms|firmware|driver|linux-(image|modules|headers|objects|signatures)|intel-(media|opencl)", re.I)
# Options of one key: which of them say something about the same key.
CAPS = ("caps:escape", "caps:ctrl_modifier", "caps:none", "ctrl:swapcaps")
RIGHT_ALT = ("compose:ralt", "altwin:swap_alt_win")
KEY_NAMES = {
    "caps:escape": "Caps Lock is Escape", "caps:ctrl_modifier": "Caps Lock is Ctrl", "caps:none": "Caps Lock does nothing", "ctrl:swapcaps": "Swap Ctrl and Caps Lock",
    "compose:ralt": "Right Alt is Compose", "lv3:ralt_switch": "Right Alt types the third character of a key", "altwin:swap_alt_win": "Swap Alt and the Windows key",
}
# Lines in custom.nix that need proprietary programs, as in lib/recipes.json.
PROPRIETARY = {"programs.steam.enable": "Steam", "hardware.xone.enable": "the wireless adapter for Xbox controllers",
               "hardware.enableAllFirmware": "the firmware of every device"}


def fix(label, *changes, when="ask"):
    return {"label": label, "when": when, "changes": [list(change) for change in changes]}


def finding(id, code, level, title, text, page, *fixes, about=()):
    paths = [change[1] for one in fixes for change in one["changes"]]
    return {"id": id, "code": code, "level": level, "title": title, "text": text, "page": page, "about": list(dict.fromkeys([*about, *paths])), "fixes": list(fixes)}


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
        yield finding("language", "LNG-01", "stop", f"There is no language {locale['language']}", "NixOS stops the build at a language it does not know. Choose one from the list, such as en_US or nl_NL.",
                      "desktop", fix(f"Use {near}", ["set", "locale.language", near]))
    if locale["formats"] and not known(locale["formats"]):
        yield finding("formats", "LNG-02", "stop", f"There is no country setting {locale['formats']}", "It is for dates, paper and money, and NixOS stops the build at one it does not know.",
                      "desktop", fix("Use the same as the language", ["set", "locale.formats", ""]))
    for code in locale["more"]:
        if not known(code):
            yield finding(f"more-{code}", "LNG-03", "stop", f"There is no language {code}", "It is in the list of more languages, and NixOS stops the build at one it does not know.",
                          "desktop", fix(f"Remove {code}", ["remove", "locale.more", code]))


def keyboard(profile):
    layout, _, variant = profile["locale"]["keyboard"].partition(":")
    if layout not in KEYBOARDS:
        yield finding("keyboard", "KEY-01", "stop", f"There is no keyboard {layout}", "NixOS tries the keyboard during the build, and stops at one it does not know.",
                      "desktop", fix("Use us", ["set", "locale.keyboard", "us"]))
    elif variant and variant not in KEYBOARDS[layout]:
        yield finding("keyboard", "KEY-02", "stop", f"The keyboard {layout} has no variant {variant}", "NixOS tries the keyboard during the build, and stops at one it does not know.",
                      "desktop", fix(f"Use {layout}", ["set", "locale.keyboard", layout]))
    keys = profile["locale"]["keyboardOptions"]
    without = lambda name, when="latest": fix(f"Without: {KEY_NAMES[name]}", ["remove", "locale.keyboardOptions", name], when=when)
    for first, second in itertools.combinations([name for name in CAPS if name in keys], 2):
        yield finding(f"caps-{first}-{second}", "KEY-03", "broken", "The Caps Lock key has two jobs", f"A key can have one. These two do not go together: {KEY_NAMES[first]}; {KEY_NAMES[second]}.",
                      "desktop", without(first), without(second))
    if "compose:ralt" in keys and "lv3:ralt_switch" in keys:
        yield finding("right-alt", "KEY-04", "broken", "The right Alt key has two jobs", "It then types the third character of a key, and is no Compose key.",
                      "desktop", without("compose:ralt"), without("lv3:ralt_switch"))
    if "altwin:swap_alt_win" in keys:
        for name in ("compose:ralt", "lv3:ralt_switch"):
            if name in keys:
                yield finding(f"swap-{name}", "KEY-05", "advice", "Alt and the Windows key are swapped on the left only", "The right Alt key has another job in your choices, so it does not become a Windows key.",
                              "desktop", without(name), without("altwin:swap_alt_win"))
    if variant in REGIONS["altGr"].get(layout, []):
        for name in RIGHT_ALT:
            if name in keys and not (name == "altwin:swap_alt_win" and "lv3:ralt_switch" in keys):
                yield finding(f"altgr-{name}", "KEY-06", "advice", "This keyboard needs its right Alt key for some characters", f"On the keyboard {profile['locale']['keyboard']}, that key is AltGr. With your choice, the characters behind it cannot be typed.",
                              "desktop", without(name))


def programs(profile):
    """What opens a file must be on the system: modules/choices.nix stops the build when it is not."""
    chosen = {name for path in LISTS for name in get(profile, path)}
    for kind, name in profile["defaultApps"].items():
        known = PROGRAMS.get(name)
        if not name or name == "firefox":
            continue
        clear = ("Use the desktop's own choice", ["set", f"defaultApps.{kind}", ""])
        if not known:
            yield finding(f"opens-{kind}", "DSK-10", "advice", f"The builder does not know the program {name}", f"It has to open {KINDS[kind]}. When no program on the ISO has that name, the build stops near its end.",
                          "desktop", fix(*clear))
            continue
        title, packages, own = known
        if own and own[0] == profile["desktop"]:
            if own[1] in profile["desktopRemove"]:
                yield finding(f"opens-{kind}", "DSK-08", "stop", f"{title} is left out, but it has to open {KINDS[kind]}", "The build stops near its end, because that program is not on the ISO.",
                              "desktop", fix(*clear, when="latest"), fix(f"Keep {title}", ["remove", "desktopRemove", own[1]], when="latest"))
        elif not chosen & set(packages):
            yield finding(f"opens-{kind}", "DSK-09", "stop", f"{title} is not on the ISO, but it has to open {KINDS[kind]}", "The build stops near its end, because that program is not on the ISO.",
                          "desktop", fix(*clear, when="usual"), fix(f"Add {title}", ["add", "packages", packages[0]]))
    for pin in profile["taskbar"]["pinned"]:
        title, packages, own = PROGRAMS.get(pin, (None, [], None))
        there = own and own[0] == profile["desktop"] and own[1] not in profile["desktopRemove"]
        if title and not there and not chosen & set(packages):
            yield finding(f"pin-{pin}", "DSK-11", "broken", f"{title} is on the taskbar, but not on the ISO", "Its place on the taskbar stays empty.",
                          "desktop", fix(f"Take {title} off the taskbar", ["remove", "taskbar.pinned", pin], when="usual"), fix(f"Add {title}", ["add", "packages", packages[0]]))


def files(profile, project):
    """What is in the settings has to be there as a file too."""
    root = Path(project)
    for path, folder, page in (("apps", "payload", "windows"), ("plugins", "payload/plugins", "windows"), ("pluginFolders", "payload/plugins", "audio"), ("iso.files", "payload/files", "export")):
        if path == "plugins" and not profile["windows"]["enable"]:
            continue
        for item in get(profile, path):
            name = item if isinstance(item, str) else item["file"]
            if path == "pluginFolders":
                if not (root / folder / name).is_dir() and (item["linux"] or profile["windows"]["enable"]):
                    yield finding(f"file-{path}-{name}", "FIL-03", "stop", f"The VST folder {name} is missing", "It is in your settings, so the build looks for it and stops. Upload the folder again, or remove it from the list.",
                                  page, fix(f"Remove {name} from the list", ["remove", path, item]))
            elif not (root / folder / name).is_file():
                yield finding(f"file-{path}-{name}", "FIL-03", "stop", f"The file {name} is missing", "It is in your settings, so the build looks for it and stops. Add the file again, or remove it from the list.",
                              page, fix(f"Remove {name} from the list", ["remove", path, item]))
    for picture in ("logo", "wallpaper", "bootImage"):
        name = profile["branding"][picture]
        if name and not (root / "branding" / name).is_file():
            yield finding(f"picture-{picture}", "FIL-04", "stop", f"The picture {name} is missing", "The build stops without it. Choose the picture again, or use the built-in one.",
                          "look", fix("Use the built-in one", ["set", f"branding.{picture}", ""]))
    if profile["icons"]["set"] == "import" and not (root / "payload/icons/icons.zip").is_file():
        yield finding("icons", "FIL-05", "stop", "The imported icons are missing", "The build stops without them. Import the zip again, or use the icons of DAW-OS.",
                      "look", fix("Use the icons of DAW-OS", ["set", "icons.set", "daw-os-glass"]))


def foreign(profile):
    """Software made for another kind of Linux."""
    for name in profile["iso"]["files"]:
        ending = name.rsplit(".", 1)[-1].lower()
        if ending not in ("deb", "rpm", "run"):
            continue
        remove = lambda when: fix(f"Leave out {name}", ["remove", "iso.files", name], when=when)
        if DRIVER_FILE.search(name):
            yield finding(f"other-linux-{name}", "FIL-01", "broken", f"The driver {name} does not work on DAW-OS",
                          "It is made for another Linux, such as Ubuntu: for the kernel of that system, and for folders that NixOS does not have. DAW-OS brings its own drivers, on the page Graphics and devices, and those stay on.",
                          "export", remove("always"))
        elif ending != "run":
            yield finding(f"foreign-{name}", "FIL-02", "advice", f"{name} cannot be installed on DAW-OS",
                          "Such packages are for Ubuntu, Debian or Fedora. You can take it to another computer on the stick. For DAW-OS itself, search for the program under Linux programs.", "export", remove("ask"))
    for name in profile["packages"]:
        if re.match(r"linux(Packages|Kernel\.packages)", name):
            yield finding(f"kernel-package-{name}", "PKG-01", "broken", f"{name} is a part of the kernel, not a program",
                          "In the list of programs it does nothing, because the kernel does not look there for its drivers. Choose drivers on the page Graphics and devices.",
                          "linux", fix(f"Remove {name}", ["remove", "packages", name], when="always"))


def own(profile, project, target):
    """Your own NixOS settings, next to the choices on the pages. The builder never changes that text itself."""
    if not profile["customModule"]:
        return
    off = fix("Turn your own settings off", ["set", "customModule", ""])
    text = own_settings(project)
    if not (Path(project) / "payload" / "custom.nix").is_file():
        yield finding("own-missing", "OWN-01", "stop", "Your own NixOS settings are on, but there are none", "The file payload/custom.nix is missing, and the build stops without it.", "expert", off)
        return
    has = lambda pattern: re.search(pattern, text)
    on = lambda name: has(rf"{re.escape(name)}\s*=\s*(lib\.mkForce\s+)?true")
    paid = [title for line, title in PROPRIETARY.items() if on(line)]
    if paid and not profile["unfree"]:
        yield finding("own-unfree", "OWN-02", "stop", "Your own NixOS settings need proprietary programs", f"NixOS refuses this while such programs are not allowed: {', '.join(paid)}.",
                      "expert", off, fix("Allow proprietary programs", ["set", "unfree", True]))
    if on("hardware.xpadneo.enable") and not profile["hardware"]["bluetooth"]:
        yield finding("own-bluetooth", "OWN-03", "stop", "Your own NixOS settings need Bluetooth, which is off", "The driver for Xbox controllers (xpadneo) turns Bluetooth on, and NixOS refuses the same setting on and off.",
                      "devices", fix("Turn Bluetooth on", ["set", "hardware.bluetooth", True]), off)
    if target != "image" and has(r"users\.users\.studio\b"):
        yield finding("own-user", "OWN-04", "stop", "Your own NixOS settings change a user that is not on the ISO", "The user studio is there on an installed system only, and NixOS refuses half a user. Write users.users.${config.daw.user or \"nixos\"} instead: that is right on both.",
                      "expert", off)
    if has(r"boot\.initrd\.luks\b"):
        encrypt = profile["install"]["encrypt"]
        title, why = "Your own NixOS settings are for an encrypted disk", "On a disk without encryption, NixOS refuses the lines about boot.initrd.luks."
        if target == "image":
            yield finding("own-encrypted", "OWN-05", "stop", title, f"{why} A ready-made disk image is never encrypted.", "expert", off)
        elif encrypt == "no":
            yield finding("own-encrypted", "OWN-06", "broken", title, f"{why} The ISO is made, but installing from it stops.",
                          "install", fix("Always encrypt the disk", ["set", "install.encrypt", "yes"]), off)
        elif encrypt == "ask":
            yield finding("own-encrypted", "OWN-07", "advice", title, f"{why} Choose encryption when you install, or make it fixed here.",
                          "install", fix("Always encrypt the disk", ["set", "install.encrypt", "yes"]), off)
    if has(r"hardware\.nvidia\.prime\b") and not any(rules.nvidia(profile, entry) for entry in (None, *profile["boot"]["entries"])):
        yield finding("own-prime", "OWN-08", "advice", "Your own NixOS settings are for NVIDIA's driver, which is not chosen", "The lines about hardware.nvidia.prime then do nothing. Choose the driver on the page Graphics and devices, or remove those lines.",
                      "expert", off)
    if has(r"boot\.kernelPackages\b") and (len(kernels(profile)) > 1 or profile["kernel"] != "default"):
        yield finding("own-kernel", "OWN-09", "advice", "The kernel is chosen in two places", "Your own NixOS settings name a kernel, and the builder has another one. Your own settings win, so other choices of a kernel do nothing.",
                      "expert", off)
    if has(r"linuxPackages_6_12\b") and profile["windows"]["enable"]:
        yield finding("own-ntsync", "OWN-10", "advice", "Windows programs are slower with kernel 6.12", "That kernel has no NTSYNC, which Wine uses to keep threads in step. Wine then does it itself, which costs more processor time.",
                      "expert", off)
    if has(r"transparent_hugepage") and "realtime" in kernels(profile):
        yield finding("own-hugepages", "OWN-11", "advice", "The realtime kernel has no large memory pages", "Your own line about transparent_hugepage does nothing there.", "expert", off)
    if profile["audio"]["server"] == "jack2" and has(r"services\.pipewire\b"):
        yield finding("own-pipewire", "OWN-12", "advice", "Your own NixOS settings are for PipeWire, which is not chosen", "With the JACK server jack2, the lines about services.pipewire do nothing.",
                      "expert", fix("Use PipeWire", ["set", "audio.server", "pipewire"]), off)
    if on("services.system76-scheduler.enable") and profile["tuning"]["dawMode"]:
        yield finding("own-priorities", "OWN-13", "advice", "Two services change the priority of programs", "DAW mode and the system76 scheduler can each undo what the other does. Measure with the Latency Checker, and keep the one that works better.",
                      "expert", fix("Do without DAW mode", ["set", "tuning.dawMode", False]), off)


def kernel(profile):
    main, used = profile["kernel"], kernels(profile)
    if "realtime" in used:
        yield finding("realtime", "ONE-01", "advice", "The realtime kernel is compiled on this computer", "That takes an hour or more, and Intel i915 graphics do not work with it. The Zen kernel is ready-made, and also meant for sound.",
                      "kernel", *([fix("Use the Zen kernel", ["set", "kernel", "zen"])] if used == ["realtime"] else []), fix("Do without the realtime kernel", *with_kernel(profile, "realtime")))
    if "zfs" in profile["storage"]["filesystems"]:
        others = ", ".join(KERNELS[name] for name in used if name != "default")
        leave = lambda when: fix("Leave ZFS out", ["remove", "storage.filesystems", "zfs"], when=when)
        if main != "default":
            yield finding("zfs", "KRN-01", "broken", "ZFS works with the standard kernel only", f"NixOS has no ZFS for each new kernel, so DAW-OS leaves it out with this one: {KERNELS[main]}.",
                          "export", leave("usual"), fix("Use the standard kernel", ["set", "kernel", "default"]))
        elif others:
            yield finding("zfs", "KRN-02", "advice", "ZFS disks do not open with every entry of the start menu", f"They work with the standard kernel, and not with an entry that has another one: {others}.",
                          "export", leave("ask"))
    blocked = {name.replace("-", "_"): name for name in profile["kernelSettings"]["blockModules"]}
    free = lambda name, when: fix(f"Do not block {name}", ["remove", "kernelSettings.blockModules", name], when=when)
    graphics = any(rules.nvidia(profile, entry) for entry in (None, *profile["boot"]["entries"]))
    chosen = {MODULES[name].replace("-", "_"): name for name in profile["hardware"]["extraDrivers"]}
    for plain, name in blocked.items():
        if plain in NEEDED:
            yield finding(f"block-{name}", "ONE-02", "advice", f"The driver {name} is blocked, but it is needed", f"Without it this can stop working: {NEEDED[plain]}.", "devices", free(name, "ask"))
        elif plain in chosen:
            yield finding(f"block-{name}", "KRN-03", "broken", f"The driver {name} is chosen and blocked", "A blocked driver does not start for its device, so the device does nothing.", "devices",
                          free(name, "usual"), fix(f"Do without {chosen[plain]}", ["remove", "hardware.extraDrivers", chosen[plain]], when="latest"))
        elif plain in ("bluetooth", "btusb") and profile["hardware"]["bluetooth"]:
            yield finding(f"block-{name}", "KRN-04", "broken", f"Bluetooth is on, but its driver {name} is blocked", "Without that driver there is no Bluetooth.", "devices",
                          free(name, "latest"), fix("Turn Bluetooth off", ["set", "hardware.bluetooth", False], when="latest"))
        elif plain.startswith("nvidia") and graphics:
            yield finding(f"block-{name}", "GPU-06", "advice", f"NVIDIA's driver is chosen, and {name} is blocked", "The screen can stay black.", "devices", free(name, "ask"))


def graphics(profile):
    entries = profile["boot"]["entries"]
    main, used = rules.driver(profile), [rules.driver(profile, entry) for entry in (None, *entries)]
    if main == "auto" and not any(entry.get("graphics", "auto") != "auto" for entry in entries):
        return
    standard = fix("Use the standard graphics driver", ["set", "hardware.graphics", "auto"],
                   *(["remove", "boot.entries", entry] for entry in entries if entry.get("graphics", "auto") != "auto"))
    if not profile["unfree"]:
        yield finding("nvidia-unfree", "GPU-01", "stop", "NVIDIA's driver needs proprietary programs", "It is proprietary itself, and NixOS refuses it while such programs are not allowed.",
                      "devices", standard, fix("Allow proprietary programs", ["set", "unfree", True]))
    if "nvidia-470" in used:
        if profile["desktop"] != "xfce":
            yield finding("nvidia-desktop", "GPU-02", "advice", f"{DESKTOPS[profile['desktop']]} probably does not start with NVIDIA's oldest driver", "Version 470 lacks a part (GBM) that this desktop needs for its picture. XFCE does without it. This was not tried on such a card.",
                          "devices", fix("Use XFCE", ["set", "desktop", "xfce"]), standard)
        if "dxvk" in profile["windows"]["parts"] and profile["windows"]["enable"]:
            leave = lambda when: fix("Leave DXVK out", ["remove", "windows.parts", "dxvk"], when=when)
            if main == "nvidia-470":
                yield finding("nvidia-dxvk", "GPU-04", "broken", "DXVK does not work with NVIDIA's oldest driver", "It needs version 575 or newer, and this one is 470. Windows programs then draw with the Direct3D of Wine, which works.", "windows", leave("always"))
            else:
                yield finding("nvidia-dxvk", "GPU-05", "advice", "DXVK does not work with one entry of the start menu", "It needs version 575 or newer of NVIDIA's driver, and that entry has 470.", "windows", leave("ask"))
    pairs = [(rules.driver(profile, entry), (entry or {}).get("kernel", profile["kernel"])) for entry in (None, *entries)]
    if any(kind != "auto" and core == "realtime" for kind, core in pairs):
        yield finding("nvidia-realtime", "GPU-07", "advice", "NVIDIA does not support the realtime kernel", "NixOS builds the driver for it all the same. When the screen stays black or sound stutters, use another kernel or the standard graphics driver.",
                      "kernel", standard, fix("Do without the realtime kernel", *with_kernel(profile, "realtime")))
    for entry in entries:
        if entry.get("graphics", "auto") != "auto" and "nomodeset" in entry.get("parameters", []):
            yield finding(f"nomodeset-{entry['name']}", "GPU-08", "advice", f"The entry {entry['name']} asks for two kinds of graphics", "nomodeset is for a start without a graphics driver, and the entry has NVIDIA's. Nobody tried them together.",
                          "kernel", fix("Take nomodeset out of the entry", ["replace", "boot.entries", entry, {**entry, "parameters": [word for word in entry["parameters"] if word not in ("nomodeset", "vga=792")]}]))


def tuning(profile):
    chosen = profile["tuning"]
    if not chosen["laptop"]:
        return
    off = fix("Do without longer battery life", ["set", "tuning.laptop", False], when="latest")
    if chosen["power"] != "automatic":
        yield finding("laptop-power", "TUN-01", "stop", "Longer battery life does not go with maximum performance", "The one saves power, and the other uses all of it. The builder refuses the two together.",
                      "kernel", off, fix("Set the performance to automatic", ["set", "tuning.power", "automatic"], when="latest"))
    if chosen["idlePolling"]:
        yield finding("laptop-polling", "TUN-02", "stop", "Longer battery life does not go with a processor that never rests", "The one saves power, and the other uses all of it. The builder refuses the two together.",
                      "kernel", off, fix("Let the processor rest", ["set", "tuning.idlePolling", False], when="latest"))


def sound(profile):
    audio, card = profile["audio"], profile["soundCard"]
    size, least, most = audio["quantum"], audio["minQuantum"], audio["maxQuantum"]
    if not least <= size <= most:
        fits = [fix(f"Use a buffer of {min(max(size, least), most)}", ["set", "audio.quantum", min(max(size, least), most)], when="latest")] if least <= most else []
        limits = [["set", f"audio.{name}", size] for name, wrong in (("minQuantum", least > size), ("maxQuantum", most < size)) if wrong]
        yield finding("buffer", "SND-01", "stop", f"The buffer of {size} is outside its limits", f"It has to be between the smallest and the largest buffer, now {least} and {most}. The builder refuses other sizes.",
                      "audio", *fits, fix("Move the limits", *limits, when="latest" if fits else "usual"))
    if audio["rate"] not in audio["allowedRates"]:
        other = [fix(f"Use {audio['allowedRates'][0]} Hz", ["set", "audio.rate", audio["allowedRates"][0]], when="latest")] if audio["allowedRates"] else []
        yield finding("rate", "SND-02", "stop", f"The sample rate {audio['rate']} is not one of the allowed rates", "The sound server may then not use the rate you chose. The builder refuses this.",
                      "audio", fix(f"Allow {audio['rate']} Hz as well", ["add", "audio.allowedRates", audio["rate"]], when="usual"), *other)
    if card["name"] and not card["match"]:
        yield finding("card-name", "SND-03", "stop", "A name for a sound card, but not for which one", "Every card would get this name. Say which card it is for, or do without the name.",
                      "audio", fix("Do without the name", ["set", "soundCard.name", ""], when="latest"), about=("soundCard.match",))
    if audio["server"] != "jack2":
        if any(value & (value - 1) for value in (size, least, most)):
            yield finding("power-of-two", "SND-08", "advice", "PipeWire makes this buffer smaller", "It rounds a buffer down to 32, 64, 128, 256 and so on. You get a shorter delay than you chose, and more risk of dropouts.",
                          "audio", *([fix(f"Use a buffer of {1 << size.bit_length() - 1}", ["set", "audio.quantum", 1 << size.bit_length() - 1])] if size & (size - 1) else []))
        return
    pipewire = lambda when="latest": fix("Use PipeWire", ["set", "audio.server", "pipewire"], when=when)
    if audio["modules"]:
        yield finding("jack2-modules", "SND-04", "broken", "The extra parts for sound need PipeWire", "Noise removal, the virtual cable, the equalizer and sound over the network are parts of PipeWire. With the JACK server jack2 they are not there.",
                      "audio", fix("Leave the extra parts out", ["set", "audio.modules", []], when="usual"), pipewire())
    if audio["jackByDefault"]:
        yield finding("jack2-pw-jack", "SND-05", "broken", "Starting music programs with pw-jack needs PipeWire", "With the JACK server jack2, music programs find JACK without it.",
                      "audio", fix("Start them as usual", ["set", "audio.jackByDefault", False], when="usual"), pipewire())
    changed = {key: value for key, value in rules.DEFAULTS["soundCard"].items() if key != "implicitFeedback" and card[key] != value}
    if changed:
        yield finding("jack2-card", "SND-06", "broken", "The settings for one sound card need PipeWire", "With the JACK server jack2 they do nothing: that server has its own buffer and sample rate, on the page Audio.",
                      "audio", fix("Leave those settings out", *(["set", f"soundCard.{key}", value] for key, value in changed.items()), when="usual"), pipewire())
    if size & (size - 1):
        yield finding("power-of-two", "SND-09", "advice", "The JACK server expects another size of buffer", "JACK asks for 32, 64, 128, 256 and so on. Whether your sound card takes another size was not tried.",
                      "audio", fix(f"Use a buffer of {1 << size.bit_length() - 1}", ["set", "audio.quantum", 1 << size.bit_length() - 1]))
    if profile["twinDesk"]:
        yield finding("jack2-twindesk", "SND-07", "advice", "TwinDesk shows this screen through PipeWire", "With the JACK server jack2, other computers cannot see the screen of this one. Sharing the mouse, keyboard and clipboard does not need it.",
                      "desktop", pipewire("ask"), fix("Leave TwinDesk out", ["set", "twinDesk", False]))


def windows(profile):
    wine = profile["windows"]
    if not wine["enable"]:
        if any(get(profile, path) for path in ("apps", "plugins", "windows.parts", "windows.manager")) or any(item["windows"] for item in profile["pluginFolders"]):
            yield finding("windows-off", "WIN-01", "advice", "Windows programs are off, but some are chosen", "Your Windows programs, Windows plug-ins and Windows parts are not on the ISO while Windows programs are off. Your list stays as it is.",
                          "windows", fix("Turn Windows programs on", ["set", "windows.enable", True]))
        return
    if not wine["vstBridge"] and any(item.get("target", "linux") != "windows" for item in [*profile["plugins"], *(f for f in profile["pluginFolders"] if f["windows"])]):
        yield finding("no-bridge", "WIN-02", "advice", "Windows plug-ins for Linux programs need the bridge, which is off", "Without yabridge they go in the folder for Windows programs, and Linux programs do not find them.",
                      "windows", fix("Turn the bridge on", ["set", "windows.vstBridge", True]))
    if wine["wine"] in ("ableton", "cubase"):
        yield finding("wine", "ONE-03", "advice", f"The Wine for {wine['wine'].capitalize()} is compiled on this computer", "The first build takes an hour or more, and needs much memory. The standard Wine is ready-made.",
                      "windows", fix("Use the standard Wine", ["set", "windows.wine", "stable"]))


def look(profile, chosen_files):
    theme, desktop = profile["theme"], profile["desktop"]
    if theme["macStyle"] != "off":
        off = lambda when: fix("Turn the MacOSStyle theme off", ["set", "theme.macStyle", "off"], when=when)
        if desktop != "gnome":
            yield finding("mac-desktop", "DSK-01", "stop", "The MacOSStyle theme works on GNOME only", "It is made of parts of GNOME, and the builder refuses it on another desktop.",
                          "look", off("usual"), fix("Use GNOME", ["set", "desktop", "gnome"]))
        for id, code, wrong, what, change in (
            ("icons", "DSK-02", profile["icons"]["set"] != rules.DEFAULTS["icons"]["set"], "icons", ["set", "icons.set", rules.DEFAULTS["icons"]["set"]]),
            ("pointer", "DSK-03", theme["cursor"] != rules.DEFAULTS["theme"]["cursor"], "mouse pointer", ["set", "theme.cursor", rules.DEFAULTS["theme"]["cursor"]]),
            ("colours", "DSK-04", theme["colors"] != [], "colours", ["set", "theme.colors", []]),
            ("taskbar", "DSK-05", theme["panelPosition"] == "top", "place for the taskbar", ["set", "theme.panelPosition", "bottom"]),
        ):
            if wrong and desktop == "gnome":
                yield finding(f"mac-{id}", code, "broken", f"The MacOSStyle theme has its own {what}", "The theme wins, so your other choice for it does nothing on this desktop.",
                              "look", fix(f"Use the {what} of the theme", change, when="usual"), off("ask"))
    if theme["glassEffect"] != "off" and desktop != "plasma":
        yield finding("glass", "DSK-06", "broken", "The glass effect works on KDE Plasma only", "On this desktop it does nothing.",
                      "look", fix("Turn the glass effect off", ["set", "theme.glassEffect", "off"], when="usual"), fix("Use KDE Plasma", ["set", "desktop", "plasma"]))
    if profile["desktopSettings"]["screenScale"] and desktop == "plasma":
        yield finding("scale", "DSK-07", "broken", "A fixed size for the screen does not work on KDE Plasma", "Plasma chooses the size for each screen itself, and you can change it in its settings.",
                      "desktop", fix("Set the size to automatic", ["set", "desktopSettings.screenScale", 0], when="usual"), fix("Use GNOME", ["set", "desktop", "gnome"]))
    if chosen_files in FILE_MANAGERS and chosen_files != OWN_FILES[desktop]:
        yield finding("file-manager", "DSK-12", "broken", f"{FILE_MANAGERS[chosen_files]} is the file manager of another desktop", "Each desktop has its own. RustyFiles and Dolphin work on all three.",
                      "files", fix("Use the file manager of this desktop", ["set", "fileManager", OWN_FILES[desktop]], when="always"))


def smooth(profile):
    text = "Version 470 lacks a part (GBM) that it needs for its picture. Your usual desktop is not affected."
    old = any(rules.driver(profile, entry) == "nvidia-470" for entry in (None, *profile["boot"]["entries"]))
    if not profile["smooth"]:
        return
    off = fix("Leave Smooth out", ["set", "smooth", False])
    if profile["audio"]["server"] == "jack2":
        yield finding("smooth-jack2", "SND-10", "advice", "Smooth controls the sound through PipeWire", "With the JACK server jack2, its volume, outputs and audio buffer do nothing.",
                      "desktop", fix("Use PipeWire", ["set", "audio.server", "pipewire"]), off)
    if old:
        yield finding("smooth-nvidia", "GPU-03", "advice", "Smooth probably does not start with NVIDIA's oldest driver", text, "desktop", off)
    if profile["locale"]["inputMethod"]:
        yield finding("smooth-typing", "DSK-13", "advice", "Typing Chinese, Japanese or Korean was not tried in Smooth", "It works on your usual desktop.", "desktop", off)


def installing(profile, target):
    install = profile["install"]
    if install["snapshots"] and install["layout"] != "btrfs":
        yield finding("snapshots", "INS-01", "stop", "Earlier versions of files need the file system Btrfs", "Ext4 cannot keep them, and the builder refuses the two together.",
                      "install", fix("Do without earlier versions", ["set", "install.snapshots", False], when="latest"), fix("Use Btrfs", ["set", "install.layout", "btrfs"], when="latest"))
    if install["secureBoot"] and install["bootLoader"] != "limine":
        yield finding("secure-boot", "INS-02", "stop", "Secure Boot needs the start menu Limine", "The other start menu has no keys of its own here, and the builder refuses the two together.",
                      "install", fix("Do without Secure Boot", ["set", "install.secureBoot", False], when="usual"), fix("Use Limine", ["set", "install.bootLoader", "limine"]))
    fixed = {"encrypt": "yes", "snapshots": True, "bootLoader": "limine", "secureBoot": True}
    if target == "image" and (install["swap"] or any(install[key] == value for key, value in fixed.items())):
        yield finding("image-install", "INS-03", "advice", "A ready-made disk image does not follow every choice under Installing", "It always has ext4, no encryption, no swap, no earlier versions of files and the usual start menu. An installation from the ISO does follow them.", "install")
    if profile["live"]["persistence"] and any("copytoram" in entry.get("parameters", []) for entry in profile["boot"]["entries"]):
        yield finding("keep-copytoram", "INS-04", "advice", "With everything in memory, the stick still has to stay in", "Your kept files are on the stick, so do not take it out while DAW-OS runs.",
                      "export", fix("Do not keep files on the stick", ["set", "live.persistence", False]))
    if profile["boot"]["textMenu"] and profile["branding"]["bootImage"]:
        yield finding("menu-picture", "INS-05", "advice", "Your picture is not in the start menu of newer computers", "You chose a start menu without pictures there. Computers that start through BIOS do show it.",
                      "kernel", fix("Show the menu with pictures", ["set", "boot.textMenu", False]))
    heavy = ["the realtime kernel"] if profile["kernel"] == "realtime" else []
    if profile["windows"]["enable"] and profile["windows"]["wine"] in ("ableton", "cubase"):
        heavy.append("the changed Wine")
    if install["autoUpdate"] == "weekly" and heavy:
        yield finding("update-compiles", "INS-06", "advice", "The weekly update can take hours", f"An installed DAW-OS compiles this again when something in it is new: {' and '.join(heavy)}. It does so at the lowest priority.",
                      "install", fix("Do not update by itself", ["set", "install.autoUpdate", "off"]))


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
        yield finding("memory", "ONE-04", "advice", "This computer has little memory for such a build", f"It has {room:.0f} GiB, and your choices compile a large program. "
                      "When the build stops without a reason, set \"Processor cores for each part\" to 2 on the page Maintain.", "maintain")


def size(profile):
    if profile["iso"]["compression"] == "none":
        yield finding("unpacked", "ONE-05", "advice", "The ISO is not packed", "It gets about three times as large, and can be too large for the stick. This is only for tests.", "export", fix("Pack it quickly", ["set", "iso.compression", "fast"]))


def urgent(found):
    """The ones that stop a build first, and advice last."""
    return sorted(found, key=lambda one: LEVELS.index(one["level"]))


def quick(project, profile=None, target="iso"):
    """What can be seen in the settings and the files. `target` is what gets built: "iso", or "image" for a disk."""
    if profile is None:
        profile = json.loads((Path(project) / "profile.json").read_text())
    if rules.values(profile):
        return []  # rules.py names those, and nothing starts with them
    chosen_files = rules.merge(rules.DEFAULTS, profile)["fileManager"]  # rules.complete changes it to one that works
    profile = rules.complete(profile)
    return urgent([
        *language(profile), *keyboard(profile), *programs(profile), *files(profile, project), *foreign(profile), *own(profile, project, target), *kernel(profile), *graphics(profile),
        *tuning(profile), *sound(profile), *windows(profile), *look(profile, chosen_files), *smooth(profile), *installing(profile, target), *size(profile), *little_memory(profile, project)])


WORDS = {
    "missing": ("PKG-02", "There is no package named {name}", "NixOS stops the build at a name it does not know. Search for the right name under Linux programs."),
    "removed": ("PKG-03", "The package {name} is gone", "NixOS renamed it or took it out, and stops the build at the old name. Search for another one under Linux programs."),
    "notPackage": ("PKG-04", "{name} is a group, not one package", "NixOS stops the build here. Search for the full name under Linux programs."),
    "broken": ("PKG-05", "The package {name} is broken in this NixOS", "NixOS knows that it cannot be built, and refuses it."),
    "insecure": ("PKG-06", "The package {name} has known security problems", "NixOS refuses it for that reason."),
    "unsupported": ("PKG-07", "The package {name} is not for this kind of computer", "NixOS refuses it for that reason."),
    "unfree": ("PKG-08", "The package {name} needs proprietary programs", "It is proprietary itself or uses a part that is, and NixOS refuses it while such programs are not allowed."),
    "compiled": ("ONE-06", "The package {name} is not ready-made", "NixOS has no finished version, so it is compiled on this computer. That can take long, or stop the build."),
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
        code, title, text = WORDS[state]
        changes, page = places(profile, name)
        fixes = [fix(f"Remove {name}", *changes, when="ask" if state in ("unfree", "compiled") else "always")] if changes else []
        if state == "unfree":
            fixes.append(fix("Allow proprietary programs", ["set", "unfree", True]))
        yield finding(f"package-{name}", code, "advice" if state == "compiled" else "stop", title.format(name=name), text, page, *fixes)
    broken = {}
    for used, drivers in answers["drivers"].items():
        for name, state in drivers.items():
            if state != "ok":
                broken.setdefault(name, []).append(used)
    for name, used in broken.items():
        yield finding(f"driver-{name}", "KRN-05", "stop", f"The driver {name} does not go with this kernel", f"NixOS cannot build it for: {', '.join(KERNELS[k] for k in used)}.",
                      "devices", fix(f"Do without {name}", ["remove", "hardware.extraDrivers", name]),
                      *([] if "default" in used else [fix("Use the standard kernel", *(change for used_by in used for change in with_kernel(profile, used_by)))]))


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
    return urgent(found)


def apply(profile, changes):
    """The settings after these changes. What is gone already is no problem."""
    return change(profile, changes)[0]


def change(profile, changes):
    """The same, and the changes that put it back."""
    profile, back = json.loads(json.dumps(rules.merge(rules.DEFAULTS, profile))), []
    for verb, path, value, *more in changes:
        *way, last = path.split(".")
        part = get(profile, ".".join(way)) if way else profile
        old = part[last]
        if verb == "set":
            part[last] = value
            back.append(["restore", path, old, value])
        elif verb == "restore":  # only when it is still as the builder left it
            if old == more[0]:
                part[last] = value
        elif verb == "remove" and value in old:
            part[last] = [item for item in old if item != value]
            back.append(["insert", path, value, old.index(value)])
        elif verb in ("add", "insert") and value not in old:
            place = more[0] if more else len(old)
            part[last] = [*old[:place], value, *old[place:]]
            back.append(["remove", path, value])
        elif verb == "replace" and value in old:
            part[last] = [more[0] if item == value else item for item in old]
            back.append(["replace", path, more[0], value])
    return profile, back[::-1]


def parts(path, old, new):
    """What is different between two values of a setting: the setting, or what came in and went out of a list."""
    if old == new:
        return set()
    if isinstance(old, list) and isinstance(new, list):
        plain = lambda item: json.dumps(item, sort_keys=True)
        return {f"{path}+{plain(item)}" for item in new if item not in old} | {f"{path}-{plain(item)}" for item in old if item not in new}
    return {path}


def latest(old, new):
    """What changed between two settings files: what the person chose last."""
    old, new = dict(rules.flatten(rules.merge(rules.DEFAULTS, old))), dict(rules.flatten(rules.merge(rules.DEFAULTS, new)))
    return set().union(*(parts(path, old.get(path), value) for path, value in new.items()))


def undoes(one, chosen):
    """Does this fix take back what was chosen last?"""
    for verb, path, value, *_ in one["changes"]:
        item = json.dumps(value, sort_keys=True)
        if path in chosen or verb == "remove" and f"{path}+{item}" in chosen or verb == "add" and f"{path}-{item}" in chosen:
            return True
        if verb == "set" and any(name.startswith(f"{path}+") for name in chosen):  # a whole list goes
            return True
    return False


def pick(one, chosen):
    """The fix that needs no question, or None. `chosen` is what the person chose last, empty when that is not known."""
    if one["level"] == "advice":
        return None
    for able in one["fixes"]:
        if able["when"] == "always":
            return able
    free = [able for able in one["fixes"] if not undoes(able, chosen)]
    for able in free:
        if able["when"] == "usual":
            return able
    known = any(name == path or name.startswith((f"{path}+", f"{path}-")) for name in chosen for path in one["about"])
    able = [able for able in free if able["when"] == "latest"]
    return able[0] if known and len(able) == 1 else None


def notice(one, able, back):
    return {"id": one["id"], "code": one["code"], "title": one["title"], "text": one["text"], "page": one["page"], "done": able["label"], "undo": back}


def settle(project, profile, chosen=(), kept=(), found=None):
    """Switch off what cannot work, and keep the rest: (the settings after that, a notice for each).

    `kept` are findings that the person undid: those stay a question. `found`: only these, from `deep`."""
    notices, chosen = [], set(chosen)
    for _ in range(100):
        now = quick(project, profile) if found is None else found
        done = {one["id"] for one in notices}
        for one in now:
            able = one["id"] not in done and one["id"] not in kept and pick(one, chosen)
            if able:
                profile, back = change(profile, able["changes"])
                notices.append(notice(one, able, back))
                break
        else:
            break
    return profile, notices

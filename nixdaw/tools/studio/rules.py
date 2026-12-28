"""What profile.json may hold. The same rules as lib/profile.nix, which has the final word."""
import json
import re
from pathlib import Path

LOOKS = json.loads((Path(__file__).resolve().parents[2] / "lib" / "looks.json").read_text())
DESKTOP_PROGRAMS = json.loads((Path(__file__).resolve().parents[2] / "lib" / "desktop-programs.json").read_text())
# The file managers to choose from, with the names of their .desktop files
FOLDERS = {"rustyfiles": "com.rustyfiles.linux", "dolphin": "org.kde.dolphin", "nautilus": "org.gnome.Nautilus", "thunar": "thunar"}
DRIVERS = json.loads((Path(__file__).resolve().parents[2] / "lib" / "drivers.json").read_text())
RECIPES = json.loads((Path(__file__).resolve().parents[2] / "lib" / "recipes.json").read_text())
BUNDLES = json.loads((Path(__file__).resolve().parents[2] / "lib" / "bundles.json").read_text())

BRANDING = {
    "name": "DAW-OS",
    "version": "1.0",
    "volumeId": "DAWOS",
    "fileName": "daw-os",
    "menuPrefix": "",
    "menuLabel": "Live",
    "edition": "",
    "website": "https://github.com/SannyGrooves/Nix-DAW-OS",
    "logo": "",
    "wallpaper": "",
    "bootImage": "",
}

DEFAULTS = {
    "schema": 1,
    "name": "daw-os",
    "kernel": "default",
    "boot": {"timeout": 10, "memtest": True, "splash": True, "splashTheme": "bgrt", "messages": False, "entries": [], "textMenu": False},
    "desktop": "plasma",  # a settings file without a desktop is from before there was a choice
    "fileManager": "rustyfiles",
    "desktopRemove": [],
    "desktopSettings": {"nightLight": False, "windowButtons": "standard", "screenScale": 0},
    "defaultApps": {"audio": "", "midi": "", "video": "", "web": ""},
    "fonts": {"extra": []},
    "browser": {"homepage": "", "languages": [], "noTelemetry": False},
    "network": {"openPorts": []},
    "twinDesk": False,
    "smooth": False,
    "theme": {
        "macStyle": "off", "mode": "dark", "accent": "#0078D4", "colors": [], "font": "Inter", "fontSize": 10, "mono": "Cascadia Code", "monoSize": 10,
        "cursor": "breeze_cursors", "cursorSize": 24, "terminalOpacity": 100,
        "panelPosition": "bottom", "panelSize": "normal", "panelFloating": False, "panelCentred": True, "panelOpacity": "adaptive", "glassEffect": "off", "glassOptics": None, "glassBlur": None,
    },
    "icons": {"set": "daw-os-glass", "theme": "", "sha256": ""},
    "locale": {"timeZone": "Europe/Amsterdam", "language": "en_US", "formats": "", "keyboard": "us", "more": [], "keyboardOptions": [], "inputMethod": []},
    "taskbar": {"pinned": ["com.rustyfiles.linux", "firefox", "org.kde.konsole", "systemsettings"]},
    "audio": {
        "server": "pipewire", "jackDevice": "hw:0", "rate": 48000, "quantum": 128, "minQuantum": 32, "maxQuantum": 2048,
        "allowedRates": [44100, 48000, 88200, 96000, 176400, 192000], "resampleQuality": 4, "jackByDefault": False, "modules": [],
        "jackPeriods": 2, "jackDesktopSound": False, "systemCheck": False, "daws": ["ardour"],
        "plugins": ["lsp-plugins", "calf", "surge-xt", "x42-plugins", "dragonfly-reverb"],
    },
    "soundCard": {
        "match": "", "name": "", "headroom": 0, "periodSize": 0, "periods": 0, "neverSleep": False, "proAudio": False, "irqMode": False,
        "disableBatch": False, "rate": 0, "format": "", "implicitFeedback": False,
    },
    "tuning": {"power": "maximum", "idlePolling": False, "dawMode": True, "tickless": False, "extraDaws": [], "smt": True, "laptop": False, "wifiAwake": False},
    "hardware": {"graphics": "auto", "mesa": [], "videoAcceleration": False, "bluetooth": True, "devices": [], "extraDrivers": []},
    "kernelSettings": {"blockModules": []},
    "memory": {"zram": False},
    "tray": {"latencyChecker": True},
    "windows": {"enable": True, "vstBridge": True, "parts": [], "scale": 100, "wine": "stable", "asio": True, "manager": "", "installLive": True},
    "branding": BRANDING,
    "packages": [],
    "unfree": False,
    "apps": [],
    "plugins": [],
    "pluginFolders": [],
    "iso": {"compression": "release", "manuals": True, "rescueTools": True, "vmTools": True, "files": []},
    "storage": {"filesystems": ["cifs", "f2fs", "ntfs", "xfs", "zfs"], "scheduler": "auto"},
    "live": {"persistence": False},
    "install": {"encrypt": "ask", "layout": "btrfs", "swap": 0, "snapshots": False, "bootLoader": "auto", "secureBoot": False, "autoLogin": False, "besideWindows": "ask", "autoUpdate": "off"},
    "extras": {"printing": False, "flatpak": False, "appimage": False},
    "customModule": "",
}


class Refused(Exception):
    def __init__(self, errors):
        super().__init__(errors)
        self.errors = errors


def known(rule, choices):
    """What a rule lets a person choose. docs/incompatability-settings-table.md has the same, and a test compares them."""
    rule.choices = choices
    return rule


def text(pattern, message):
    return known(lambda value: None if isinstance(value, str) and re.fullmatch(pattern, value) else message, "text")


def one_of(*values):
    # `True == 1` in Python, so compare the type as well.
    ok = lambda value: any(type(value) is type(v) and value == v for v in values)
    return known(lambda value: None if ok(value) else "one of: " + ", ".join(map(str, values)), values)


def switch(value):
    return None if isinstance(value, bool) else "on or off"


switch.choices = (False, True)


def number(low, high):
    ok = lambda value: type(value) is int and low <= value <= high
    return known(lambda value: None if ok(value) else f"a whole number from {low} to {high}", f"{low} to {high}")


def optional(rule):
    return known(lambda value: None if value is None else rule(value), rule.choices)


def names(pattern, message, most=200):
    def rule(value):
        if not isinstance(value, list) or len(value) > most:
            return f"a list of at most {most}"
        bad = [v for v in value if not isinstance(v, str) or not re.fullmatch(pattern, v)]
        if bad:
            return f"{message}: {bad[0]}"
        if len(set(value)) != len(value):
            return "the same name is in the list twice"
        return None
    return rule


PACKAGE = r"[A-Za-z0-9_][A-Za-z0-9_+.-]{0,79}"
KERNELS = ("default", "latest", "zen", "realtime")
GRAPHICS = ("auto", "nvidia", "nvidia-580", "nvidia-470")


def entries(value):
    """More entries in the start menu of the ISO."""
    if not isinstance(value, list) or len(value) > 6:
        return "at most 6 entries"
    for entry in value:
        if not isinstance(entry, dict) or set(entry) - {"name", "kernel", "graphics", "parameters"}:
            return "each entry has a name, and a kernel, graphics or parameters"
        name, words = entry.get("name"), entry.get("parameters", [])
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._-]{0,31}", name):
            return "each entry needs a name, of letters, digits, space . _ - only, at most 32"
        if entry.get("kernel", "default") not in KERNELS:
            return f"{name}: no such kernel"
        if entry.get("graphics", "auto") not in GRAPHICS:
            return f"{name}: no such graphics driver"
        if not isinstance(words, list) or len(words) > 10 or not all(isinstance(w, str) and re.fullmatch(r"[A-Za-z0-9._,:=-]{1,100}", w) for w in words):
            return f"{name}: at most 10 parameters, of letters, digits and . _ , : = -"
        if "kernel" not in entry and "graphics" not in entry and not words:
            return f"{name}: choose a kernel or graphics driver, or give a parameter"
    if len({entry["name"].lower() for entry in value}) != len(value):
        return "two entries have the same name"
    return None


def menu(profile):
    """The entries after the first one in the start menu of the ISO, with the one hosts/iso.nix adds next to NVIDIA's driver."""
    listed = profile["boot"]["entries"]
    if profile["hardware"]["graphics"] == "auto" or any("nomodeset" in entry.get("parameters", []) for entry in listed):
        return listed
    return [*listed, {"name": "Safe graphics", "parameters": ["nomodeset", "vga=792"]}]


def driver(profile, entry=None):
    """The graphics driver of this entry of the start menu. Without an entry: the first one."""
    entry = entry or {}
    usual = "auto" if "nomodeset" in entry.get("parameters", []) else profile["hardware"]["graphics"]
    return entry.get("graphics", usual)


def nvidia(profile, entry=None):
    """Does this entry of the start menu use NVIDIA's own driver? Without an entry: the first one."""
    return driver(profile, entry) != "auto"


APP_NAME = r"[A-Za-z0-9][A-Za-z0-9 ._+-]{0,47}"
APP_FILE = r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}\.[eE][xX][eE]"


def apps(value):
    if not isinstance(value, list):
        return "a list of programs"
    for app in value:
        if not isinstance(app, dict) or set(app) != {"name", "file"}:
            return "each program needs a name and a file"
        if not isinstance(app["name"], str) or not re.fullmatch(APP_NAME, app["name"]):
            return "menu name: letters, digits, space . _ + - only, at most 48"
        if not isinstance(app["file"], str) or not re.fullmatch(APP_FILE, app["file"]):
            return "file name: letters, digits . _ - only, ending in .exe"
    files = [app["file"].lower() for app in value]
    return "two programs use the same file" if len(set(files)) != len(files) else None


PLUGIN_NAME = r"[A-Za-z0-9][A-Za-z0-9 ._+()-]{0,79}"
PLUGIN_TARGETS = ("linux", "windows", "both")
PLUGIN_SWITCHES = r'[A-Za-z0-9 ._,:;=/+()\\"-]{0,200}'
# Windows parts that winetricks can fetch at the first start.
PARTS = ("vcrun2022", "vcrun2013", "vcrun2010", "corefonts", "d3dcompiler_47", "dxvk")
PLUGIN_FILE = r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}\.([eE][xX][eE]|[mM][sS][iI])"


def plugins(value):
    if not isinstance(value, list) or len(value) > 500:
        return "a list of at most 500 installers"
    for item in value:
        if not isinstance(item, dict) or set(item) - {"firstStart", "target", "switches"} != {"name", "file", "sha256"} \
                or not all(isinstance(v, str) for k, v in item.items() if k != "firstStart"):
            return "each installer needs a name, a file and its SHA-256"
        if not isinstance(item.get("firstStart", False), bool):
            return "install by itself: on or off"
        if item.get("target", "linux") not in PLUGIN_TARGETS:
            return "an installer is for: " + ", ".join(PLUGIN_TARGETS)
        if not re.fullmatch(PLUGIN_SWITCHES, item.get("switches", "")) or item.get("switches", "").count('"') % 2:
            return 'switches: letters, digits, spaces and . _ , : ; = / + ( ) \\ - only, with quotes in pairs, at most 200'
        if not re.fullmatch(PLUGIN_NAME, item["name"]):
            return "name: letters, digits, space . _ + ( ) - only, at most 80"
        if not re.fullmatch(PLUGIN_FILE, item["file"]):
            return "file name: letters, digits . _ - only, ending in .exe or .msi"
        if not re.fullmatch(r"[0-9a-f]{64}", item["sha256"]):
            return "that is not a SHA-256"
    files = [item["file"].lower() for item in value]
    return "two installers use the same file" if len(set(files)) != len(files) else None


PLUGIN_FOLDER = r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}"


def plugin_folders(value):
    """Whole folders with plug-ins that need no installer. linux and windows say how many are in it."""
    if not isinstance(value, list) or len(value) > 50:
        return "a list of at most 50 folders"
    for item in value:
        if not isinstance(item, dict) or set(item) - {"target"} != {"name", "file", "sha256", "linux", "windows"}:
            return "each folder needs a name, a folder, its SHA-256 and how many plug-ins it has"
        if not isinstance(item["name"], str) or not re.fullmatch(PLUGIN_NAME, item["name"]):
            return "name: letters, digits, space . _ + ( ) - only, at most 80"
        if not isinstance(item["file"], str) or not re.fullmatch(PLUGIN_FOLDER, item["file"]) or re.search(r"\.(exe|msi|json)$", item["file"], re.I):
            return "folder name: letters, digits . _ - only"
        if not isinstance(item["sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", item["sha256"]):
            return "that is not a SHA-256"
        if any(type(item[key]) is not int or item[key] < 0 for key in ("linux", "windows")) or not item["linux"] + item["windows"]:
            return "a folder needs at least one plug-in"
        if item.get("target", "linux") not in PLUGIN_TARGETS:
            return "Windows plug-ins are for: " + ", ".join(PLUGIN_TARGETS)
    folders = [item["file"].lower() for item in value]
    return "two folders have the same name" if len(set(folders)) != len(folders) else None


ISO_FILE = r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}"


def files(value):
    if not isinstance(value, list) or len(value) > 50 or not all(isinstance(name, str) for name in value):
        return "a list of at most 50 files"
    if not all(re.fullmatch(ISO_FILE, name) for name in value):
        return "file name: letters, digits . _ - only, at most 64"
    if "autorun.inf" in [name.lower() for name in value]:
        return "autorun.inf would make Windows start something by itself"
    return "two files have the same name" if len({name.lower() for name in value}) != len(value) else None


def some_of(*choices):
    def rule(value):
        if not isinstance(value, list) or not all(any(type(v) is type(c) and v == c for c in choices) for v in value) or len(set(value)) != len(value):
            return "each at most once, from: " + ", ".join(map(str, choices))
        return None
    return known(rule, choices)


def colors(value):
    if not isinstance(value, list) or len(value) not in (0, 16) or not all(isinstance(v, str) and re.fullmatch(r"[0-9a-f]{6}", v) for v in value):
        return "none, or sixteen colours such as 1e1e2e"
    return None


def ports(value):
    """Openings in the firewall."""
    if not isinstance(value, list) or len(value) > 40:
        return "at most 40 openings"
    for item in value:
        found = re.fullmatch(r"(tcp|udp):([1-9][0-9]{0,4})(?:-([1-9][0-9]{0,4}))?", item) if isinstance(item, str) else None
        if not found or not int(found[2]) <= int(found[3] or found[2]) <= 65535:
            return f"such as udp:9000 or tcp:8000-8010, up to 65535, not: {item}"
    return "the same opening is in the list twice" if len(set(value)) != len(value) else None


KEYS = ("caps:escape", "caps:ctrl_modifier", "caps:none", "ctrl:swapcaps", "compose:ralt", "compose:rctrl", "compose:menu", "lv3:ralt_switch",
        "altwin:swap_alt_win", "numpad:mac")
FIREFOX = ("cs", "da", "de", "el", "es-ES", "fi", "fr", "hu", "it", "ja", "ko", "nb-NO", "nl", "pl", "pt-BR", "pt-PT", "ro", "ru", "sv-SE", "tr", "uk",
           "zh-CN", "zh-TW")
RATES = (44100, 48000, 88200, 96000, 176400, 192000)

RULES = {
    "theme.colors": colors,
    "theme.font": one_of(*LOOKS["fonts"]),
    "theme.fontSize": number(7, 20),
    "theme.mono": one_of(*LOOKS["mono"]),
    "theme.monoSize": number(7, 24),
    "theme.cursor": one_of(*LOOKS["cursors"]),
    "theme.cursorSize": number(16, 64),
    "theme.terminalOpacity": number(40, 100),
    "theme.panelPosition": one_of("bottom", "top"),
    "theme.panelSize": one_of("small", "normal", "large"),
    "theme.panelFloating": switch,
    "theme.panelCentred": switch,
    "theme.panelOpacity": one_of("adaptive", "opaque", "translucent"),
    "theme.glassEffect": one_of("off", "subtle", "standard", "strong"),
    "theme.glassOptics": optional(number(0, 300)),
    "theme.glassBlur": optional(number(1, 15)),
    "icons.set": one_of("daw-os", "daw-os-glass", "fluent", "import"),
    "icons.theme": text(r"([A-Za-z0-9][A-Za-z0-9._-]{0,63})?", "import the icons instead"),
    "icons.sha256": text(r"([0-9a-f]{64})?", "import the icons instead"),
    "schema": one_of(1),
    "name": text(r"[A-Za-z0-9]([A-Za-z0-9-]{0,14}[A-Za-z0-9])?", "letters, digits and - only, at most 16"),
    "kernel": one_of("default", "latest", "zen", "realtime"),
    "boot.timeout": number(1, 60),
    "boot.memtest": switch,
    "boot.splash": switch,
    "boot.splashTheme": one_of("bgrt", "spinner"),
    "boot.messages": switch,
    "boot.entries": entries,
    "boot.textMenu": switch,
    "theme.macStyle": one_of("off", "whitesur", "tahoe"),
    "theme.mode": one_of("dark", "light"),
    "theme.accent": text(r"#[0-9A-Fa-f]{6}", "a colour such as #0078D4"),
    "locale.timeZone": text(r"[A-Za-z0-9_+-]+(/[A-Za-z0-9_+-]+){0,2}", "a name such as Europe/Amsterdam"),
    "locale.language": text(r"[a-z]{2,3}_[A-Z]{2}", "a code such as en_US or nl_NL"),
    "locale.formats": text(r"([a-z]{2,3}_[A-Z]{2})?", "empty, or a code such as nl_NL"),
    "locale.keyboard": text(r"[a-z]{2,8}(:[a-z0-9_-]{1,24})?", "a layout such as us, de or us:intl"),
    "locale.more": names(r"[a-z]{2,3}_[A-Z]{2}", "a code such as de_DE, not", 40),
    "locale.keyboardOptions": some_of(*KEYS),
    "locale.inputMethod": some_of("chinese", "japanese", "korean"),
    "desktopRemove": some_of(*(name for programs in DESKTOP_PROGRAMS.values() for name in programs)),
    "desktopSettings.nightLight": switch,
    "desktopSettings.windowButtons": one_of("standard", "left", "close"),
    "desktopSettings.screenScale": one_of(0, 100, 200),
    **{f"defaultApps.{kind}": text(rf"({PACKAGE})?", "the name of a program's .desktop file, such as firefox") for kind in ("audio", "midi", "video", "web")},
    "fonts.extra": some_of("cjk", "world"),
    "browser.homepage": text(r"(https?://[A-Za-z0-9._~:/?#&=%+-]{1,200})?", "empty, or an address that starts with https://"),
    "browser.languages": some_of(*FIREFOX),
    "browser.noTelemetry": switch,
    "network.openPorts": ports,
    "desktop": one_of("gnome", "plasma", "xfce"),
    "fileManager": one_of(*FOLDERS),
    "twinDesk": switch,
    "smooth": switch,
    "taskbar.pinned": names(PACKAGE, "not a program name", 12),
    "audio.server": one_of("pipewire", "jack2"),
    "audio.jackDevice": text(r"hw:[A-Za-z0-9_]{1,32}(,[0-9]{1,2})?", "a sound card such as hw:0"),
    "audio.rate": one_of(*RATES),
    "audio.quantum": number(32, 2048),
    "audio.minQuantum": number(16, 2048),
    "audio.maxQuantum": number(32, 8192),
    "audio.allowedRates": some_of(*RATES),
    "audio.resampleQuality": number(0, 14),
    "audio.jackByDefault": switch,
    "audio.modules": some_of("noiseRemoval", "virtualCable", "equalizer", "network"),
    "audio.jackPeriods": number(2, 8),
    "audio.jackDesktopSound": switch,
    "audio.systemCheck": switch,
    "soundCard.match": text(r"[A-Za-z0-9._-]{0,100}", "letters, digits . _ - only, at most 100"),
    "soundCard.name": text(r"([A-Za-z0-9][A-Za-z0-9 ._+-]{0,39})?", "letters, digits, space . _ + - only, at most 40"),
    "soundCard.headroom": number(0, 8192),
    "soundCard.periodSize": one_of(0, 16, 32, 64, 128, 256, 512, 1024, 2048),
    "soundCard.periods": one_of(0, 2, 3, 4, 6, 8, 16),
    "soundCard.neverSleep": switch,
    "soundCard.proAudio": switch,
    "soundCard.irqMode": switch,
    "soundCard.disableBatch": switch,
    "soundCard.rate": one_of(0, *RATES),
    "soundCard.format": one_of("", "S16LE", "S24LE", "S24_32LE", "S32LE"),
    "soundCard.implicitFeedback": switch,
    "audio.daws": names(PACKAGE, "not a package name"),
    "audio.plugins": names(PACKAGE, "not a package name"),
    "tuning.power": one_of("maximum", "automatic"),
    "tuning.idlePolling": switch,
    "tuning.dawMode": switch,
    "tuning.tickless": switch,
    "tuning.extraDaws": names(r"[A-Za-z0-9._-]{1,64}", "not a program name"),
    "tuning.smt": switch,
    "live.persistence": switch,
    "iso.vmTools": switch,
    "iso.files": lambda value: files(value),
    "install.encrypt": one_of("ask", "yes", "no"),
    "install.layout": one_of("btrfs", "ext4"),
    "install.besideWindows": one_of("ask", "no"),
    "install.swap": number(0, 64),
    "install.snapshots": switch,
    "install.bootLoader": one_of("auto", "limine"),
    "install.secureBoot": switch,
    "install.autoLogin": switch,
    "install.autoUpdate": one_of("off", "weekly"),
    "tuning.laptop": switch,
    "tuning.wifiAwake": switch,
    "hardware.graphics": one_of(*GRAPHICS),
    "hardware.mesa": some_of("opencl", "tools"),
    "hardware.videoAcceleration": switch,
    "hardware.bluetooth": switch,
    "hardware.devices": some_of("streamdeck", "tablet"),
    "hardware.extraDrivers": some_of(*DRIVERS),
    "kernelSettings.blockModules": names(r"[A-Za-z0-9_-]{1,56}", "not the name of a driver", 40),
    "memory.zram": switch,
    "tray.latencyChecker": switch,
    "windows.enable": switch,
    "windows.vstBridge": switch,
    "windows.parts": some_of(*PARTS),
    "windows.scale": one_of(100, 125, 150, 175, 200),
    "windows.wine": one_of("stable", "staging", "ableton", "cubase"),
    "windows.asio": switch,
    "windows.manager": one_of("", "bottles", "lutris", "heroic"),
    "windows.installLive": switch,
    "branding.name": text(r"[A-Za-z0-9][A-Za-z0-9 ._-]{0,31}", "letters, digits, space . _ - only, at most 32"),
    "branding.version": text(r"[A-Za-z0-9._-]{1,16}", "letters, digits . _ - only, at most 16"),
    "branding.volumeId": text(r"[A-Z0-9_-]{1,32}", "capital letters, digits _ - only, at most 32"),
    "branding.fileName": text(r"[A-Za-z0-9][A-Za-z0-9._-]{0,47}", "letters, digits . _ - only"),
    "branding.menuPrefix": text(r"[A-Za-z0-9 ._-]{0,16}", "letters, digits, space . _ - only, at most 16"),
    "branding.edition": text(r"([A-Za-z0-9][A-Za-z0-9 ._-]{0,31})?", "letters, digits, space . _ - only, at most 32"),
    "branding.menuLabel": text(r"[A-Za-z0-9 ._-]{0,32}", "letters, digits, space . _ - only, at most 32"),
    "branding.website": text(r"(https://[A-Za-z0-9._~/-]{1,200})?", "empty, or an https:// address"),
    "branding.logo": text(r"(logo\.(png|svg))?", "upload the logo instead"),
    "branding.wallpaper": text(r"(wallpaper\.(png|jpg))?", "upload the picture instead"),
    "branding.bootImage": text(r"(bootImage\.(png|jpg))?", "upload the picture instead"),
    "packages": names(PACKAGE, "not a package name"),
    "unfree": switch,
    "apps": apps,
    "plugins": plugins,
    "pluginFolders": plugin_folders,
    "iso.compression": one_of("release", "balanced", "fast", "none"),
    "iso.manuals": switch,
    "iso.rescueTools": switch,
    "storage.filesystems": some_of("cifs", "exfat", "f2fs", "ntfs", "xfs", "zfs"),
    "storage.scheduler": one_of("auto", "bfq"),
    "extras.printing": switch,
    "extras.flatpak": switch,
    "extras.appimage": switch,
    "customModule": one_of("", "custom.nix"),
}


def merge(base, changes):
    """`changes` over `base`. Lists and plain values replace, sections merge."""
    result = dict(base)
    for key, value in changes.items():
        both = isinstance(result.get(key), dict) and isinstance(value, dict)
        result[key] = merge(result[key], value) if both else value
    return result


# The settings a new builder starts with: the profile.json in the download. DEFAULTS is what an older file leaves out.
START = merge(DEFAULTS, {
    "desktop": "gnome",
    "taskbar": {"pinned": ["com.rustyfiles.linux", "firefox", "org.gnome.Ptyxis", "org.gnome.Settings"]},
})


def flatten(data, prefix=""):
    for key, value in data.items():
        if isinstance(value, dict) and prefix == "" and isinstance(DEFAULTS.get(key), dict):
            yield from flatten(value, key + ".")
        else:
            yield prefix + key, value


def values(profile):
    """Every value that is not allowed, whatever the other settings are, as {"audio.rate": "message"}."""
    if not isinstance(profile, dict):
        return {"profile": "not a settings file"}
    errors = {}
    for key, default in DEFAULTS.items():
        if isinstance(default, dict) and not isinstance(profile.get(key, {}), dict):
            errors[key] = "a group of settings"
    for path, value in flatten({k: v for k, v in profile.items() if k not in errors}):
        rule = RULES.get(path)
        problem = rule(value) if rule else "unknown setting"
        if problem:
            errors[path] = problem
    icons = profile.get("icons", {})
    if not errors and icons.get("set") == "import" and not (icons.get("theme") and icons.get("sha256")):
        errors["icons.set"] = "import a zip with icons first"
    return errors


def validate(profile):
    """Every problem in a complete profile: the values, and then the settings that lib/profile.nix refuses together.
    compat.py has a repair for each of those."""
    errors = values(profile)
    if errors:
        return errors
    done = merge(DEFAULTS, profile)
    audio, install, tuning = done["audio"], done["install"], done["tuning"]
    if done["theme"]["macStyle"] != "off" and done["desktop"] != "gnome":
        errors["desktop"] = "the MacOSStyle theme is made for GNOME. Choose GNOME, or turn that theme off first"
    if not audio["minQuantum"] <= audio["quantum"] <= audio["maxQuantum"]:
        errors["audio.quantum"] = f"between the smallest and the largest buffer, {audio['minQuantum']} and {audio['maxQuantum']}"
    if audio["rate"] not in audio["allowedRates"]:
        errors["audio.allowedRates"] = f"the sample rate itself, {audio['rate']}, must be one of them"
    if done["soundCard"]["name"] and not done["soundCard"]["match"]:
        errors["soundCard.match"] = "say which card gets that name, or every card gets it"
    if not done["unfree"] and any(entry.get("graphics", "auto") != "auto" for entry in [done["hardware"], *done["boot"]["entries"]]):
        errors["unfree"] = "NVIDIA's driver is proprietary. Allow proprietary programs, or choose the standard graphics driver"
    if install["snapshots"] and install["layout"] != "btrfs":
        errors["install.snapshots"] = "earlier versions of files need the file system Btrfs"
    if install["secureBoot"] and install["bootLoader"] != "limine":
        errors["install.secureBoot"] = "this needs the start menu Limine"
    if tuning["laptop"] and (tuning["power"] != "automatic" or tuning["idlePolling"]):
        errors["tuning.laptop"] = "this saves power, and maximum performance or no processor sleep does not. Choose one"
    return errors


def complete(profile):
    done = merge(DEFAULTS, profile)
    # The pinned file manager is the chosen one: settings from before RustyFiles still pin Dolphin.
    # modules/file-manager.nix does the same for the ISO.
    pins = done["taskbar"]["pinned"]
    if done["fileManager"] in ("nautilus", "thunar"):  # these two work on their own desktop only
        done["fileManager"] = {"gnome": "nautilus", "plasma": "dolphin", "xfce": "thunar"}.get(done["desktop"], done["fileManager"])
    chosen = FOLDERS.get(str(done["fileManager"]))
    if chosen and chosen not in pins:
        named = [chosen if pin in FOLDERS.values() else pin for pin in pins]
        done["taskbar"] = {**done["taskbar"], "pinned": list(dict.fromkeys(named))}
    return done

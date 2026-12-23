"""Turn a zip with icons into icon themes that the desktop can use.

Two kinds of zip work: an icon pack with an index.theme in every theme folder, or just pictures.
Pictures without a theme become one theme; a picture replaces the icon with the same name, and all
other icons come from the DAW-OS set. The result is a new, tidy zip: only checked pictures, names
that are safe, and links that stay inside."""
import base64
import configparser
import io
import posixpath
import re
import struct
import zipfile

from rules import Refused

MOST_FILES = 150_000
MOST_BYTES = 1 << 30  # unpacked
ONE_FILE = 20 << 20
PNG = b"\x89PNG\r\n\x1a\n"
OWN = "My-Icons"
# Names that are already on the system.
TAKEN = {"daw-os", "daw-os-dark", "daw-os-glass", "daw-os-glass-dark", "hicolor", "breeze", "breeze-dark"}
# What the builder shows of a set.
SHOWN = ["folder", "user-home", "user-trash", "drive-harddisk", "computer", "audio-card", "audio-headphones", "audio-volume-high",
         "media-playback-start", "media-record", "text-x-generic", "audio-x-generic", "system-file-manager", "firefox", "utilities-terminal",
         "preferences-system", "edit-copy", "edit-delete", "document-save", "document-open", "network-wireless", "battery",
         "system-search", "applications-multimedia"]
SAME = {  # other names for the same thing, for packs that lack the first
    "system-file-manager": ["org.kde.dolphin", "rustyfiles"], "utilities-terminal": ["org.kde.konsole", "konsole"], "preferences-system": ["systemsettings"],
    "firefox": ["internet-web-browser"], "network-wireless": ["network-wireless-signal-excellent", "network-wireless-100"],
    "battery": ["battery-100", "battery-full"], "system-search": ["plasma-search", "edit-find"], "folder": ["inode-directory"],
}


def safe(name):
    name = re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip(".-_")[:64]
    return name or OWN


def picture(data):
    """svg, png or None. What is inside counts, not the name."""
    if data.startswith(PNG) and len(data) > 32:
        return "png"
    start = data[:65536].lstrip(b"\xef\xbb\xbf \t\r\n")
    if start.startswith(b"<") and b"<svg" in start:
        return "svg"
    return None


def png_size(data):
    return struct.unpack(">I", data[16:20])[0]


def tidy(source, title="", dark=True):
    """(zip as bytes, theme names, facts) from an uploaded zip."""
    try:
        archive = zipfile.ZipFile(source)
        members = [m for m in archive.infolist() if not m.is_dir()]
    except (zipfile.BadZipFile, ValueError, OSError):
        raise Refused({"icons": "this is not a zip file"})
    with archive:
        if len(members) > MOST_FILES:
            raise Refused({"icons": f"more than {MOST_FILES} files"})
        if sum(m.file_size for m in members) > MOST_BYTES:
            raise Refused({"icons": "larger than 1 GB when unpacked"})
        files, links, skipped = {}, {}, 0
        try:
            for member in members:
                # Older Windows tools write \ between folders.
                path = posixpath.normpath(member.filename.replace("\\", "/"))
                if path.startswith(("/", "../")) or path == ".." or "__MACOSX" in path or posixpath.basename(path).startswith("._"):
                    continue
                if member.flag_bits & 1:
                    raise Refused({"icons": "the zip has a password"})
                if member.file_size > ONE_FILE:
                    skipped += 1
                    continue
                name = posixpath.basename(path)
                data = archive.read(member)
                if (member.external_attr >> 16) & 0o170000 == 0o120000:
                    links[path] = data.decode(errors="replace")
                elif name == "index.theme":
                    files[path] = data
                elif picture(data):
                    files[path] = data
                elif name.lower().endswith((".svg", ".png")) and len(data) < 300 and b"<" not in data:
                    links[path] = data.decode(errors="replace").strip()  # a link that Windows made a text file of
                else:
                    skipped += not name.lower().endswith((".md", ".txt", ".cache", ".license")) and name not in ("LICENSE", "COPYING", "AUTHORS")
        except (zipfile.BadZipFile, NotImplementedError, RuntimeError, EOFError, OSError, ValueError):
            raise Refused({"icons": "the zip is damaged, or packed in a way that is not supported"})
    roots = [posixpath.dirname(p) for p in files if posixpath.basename(p) == "index.theme"]
    roots = [r for r in roots if directories(files[posixpath.join(r, "index.theme")])]
    out = {}
    names = pack(files, links, roots, out, dark) if roots else loose(files, links, title, out, dark)
    pictures = sum(kind in ("file", "link") for kind, _ in out.values()) - len(names)
    if pictures < 1:
        raise Refused({"icons": "there are no .svg or .png pictures in it"})
    # Packs hold the same picture under many names. One copy and links are much smaller.
    first = {}
    for path in sorted(out):
        kind, data = out[path]
        if kind == "file" and not path.endswith("/index.theme"):
            theme = path.split("/")[0]
            original = first.setdefault((theme, data), path)
            if original != path:
                out[path] = ("link", posixpath.relpath(original, posixpath.dirname(path)))
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(out):
            kind, data = out[path]
            entry = zipfile.ZipInfo(path, (1980, 1, 1, 0, 0, 0))  # the same icons give the same checksum
            entry.create_system = 3
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = (0o120777 if kind == "link" else 0o100644) << 16
            archive.writestr(entry, data)
    return packed.getvalue(), names, {"pictures": pictures, "skipped": skipped}


def reader(data):
    ini = configparser.RawConfigParser(strict=False, interpolation=None, delimiters=("=",), comment_prefixes=("#",))
    ini.optionxform = str
    try:
        ini.read_string(data.decode("utf-8", "replace").lstrip("\ufeff"))
    except configparser.Error:
        return None
    return ini


def written(ini):
    text = io.StringIO()
    ini.write(text, space_around_delimiters=False)
    return text.getvalue().encode()


def directories(data):
    ini = reader(data)
    return ini.get("Icon Theme", "Directories", fallback="") if ini else ""


def inherits(ini, dark, me, own=()):
    """Whatever a pack lacks comes from what it names itself, and then from DAW-OS."""
    after = ["daw-os-glass-dark", "Fluent-dark", "breeze-dark", "breeze"] if dark else ["daw-os-glass", "Fluent", "breeze"]
    asked = [n.strip() for n in ini.get("Icon Theme", "Inherits", fallback="").split(",") if n.strip() and n.strip() != "hicolor"]
    asked = [safe(n) if n in own else n for n in asked]
    return ",".join(dict.fromkeys(n for n in [*asked, *after, "hicolor"] if n != me))


def is_dark(name, all_names, desktop):
    """Packs often come in pairs, such as Name and Name-dark. Alone, a set follows the desktop."""
    name = name.lower()
    if "dark" in name or "light" in name:
        return "dark" in name
    return desktop and not any("dark" in n.lower() for n in all_names)


def pack(files, links, roots, out, dark):
    """An icon pack: copy its theme folders."""
    names = {}
    for root in sorted(roots):
        name = safe(posixpath.basename(root) or "Icons")
        if name.lower() in TAKEN:
            name = "My-" + name
        while name in names.values():
            name += "-2"
        names[root] = name
    own = {posixpath.basename(r) for r in roots}
    where = {}  # old path -> new path, to follow links with
    for path in [*files, *links]:
        root = max((r for r in roots if path.startswith(r + "/") or not r), key=len, default=None)
        if root is None:
            continue
        inside = path[len(root) + 1:] if root else path
        if re.fullmatch(r"[^\x00-\x1f\x7f]+", inside):
            where[path] = names[root] + "/" + inside
    for path, data in files.items():
        if path not in where:
            continue
        if posixpath.basename(path) == "index.theme":
            if posixpath.dirname(path) not in names:
                continue
            ini = reader(data)
            name = names[posixpath.dirname(path)]
            ini.set("Icon Theme", "Inherits", inherits(ini, is_dark(name, names.values(), dark), name, own))
            data = written(ini)
        out[where[path]] = ("file", data)
    # A link can also stand for a whole folder: "scalable@2x" is often a link to "scalable".
    for path in list(where):
        folder, new = posixpath.dirname(path), posixpath.dirname(where[path])
        while folder and new and folder not in where:
            where[folder] = new
            folder, new = posixpath.dirname(folder), posixpath.dirname(new)
    for path in links:
        target = follow(path, files, links, where)
        if path in where and target in where and not (where[path] + "/").startswith(where[target] + "/"):
            out[where[path]] = ("link", posixpath.relpath(where[target], posixpath.dirname(where[path])))
    return sorted(names.values())


def follow(path, files, links, known):
    for _ in range(10):
        if path not in links:
            return path if path in files or path in known else None
        path = posixpath.normpath(posixpath.join(posixpath.dirname(path), links[path].replace("\\", "/")))
    return None


def loose(files, links, title, out, dark):
    """Just pictures: one theme of them, by file name."""
    name = safe(title) if title else OWN
    if name.lower() in TAKEN:
        name = OWN
    sizes = set()
    for path, data in files.items():
        kind = picture(data)
        if not kind:
            continue
        stem = re.sub(r"[^A-Za-z0-9._+-]+", "-", posixpath.basename(path).rsplit(".", 1)[0]).strip("-")
        if not stem:
            continue
        folder = "scalable" if kind == "svg" else str(min(max(png_size(data), 8), 1024))
        sizes.add(folder)
        out[f"{name}/{folder}/{stem}.{kind}"] = ("file", data)
    order = sorted(sizes, key=lambda s: -1 if s == "scalable" else int(s))
    ini = reader(b"[Icon Theme]\n")
    lines = ["[Icon Theme]", f"Name={name}", "Comment=Made by the ISO DAW Builder", f"Inherits={inherits(ini, dark, name)}",
             "FollowsColorScheme=true", "Example=folder", "Directories=" + ",".join(order)]
    for folder in order:
        lines += ["", f"[{folder}]"]
        lines += ["Size=48", "MinSize=8", "MaxSize=512", "Type=Scalable"] if folder == "scalable" else [f"Size={folder}", "MinSize=8", "MaxSize=512", "Type=Scalable"]
    out[f"{name}/index.theme"] = ("file", written(reader("\n".join(lines).encode())))
    return [name]


def samples(path, theme):
    """Some well-known icons of a theme, as data addresses for the page."""
    with zipfile.ZipFile(path) as archive:
        found = {}
        for member in archive.infolist():
            folder, _, name = member.filename.rpartition("/")
            stem, _, ending = name.rpartition(".")
            if member.filename.startswith(theme + "/") and ending in ("svg", "png"):
                found.setdefault(stem, []).append(member)
        shown = {}
        for name in SHOWN:
            options = next((found[n] for n in [name, *SAME.get(name, [])] if n in found), None)
            if not options:
                continue
            member = max(options, key=score)
            seen = 0
            while (member.external_attr >> 16) & 0o170000 == 0o120000 and seen < 10:
                target = posixpath.normpath(posixpath.join(posixpath.dirname(member.filename), archive.read(member).decode()))
                member, seen = archive.getinfo(target), seen + 1
            data = archive.read(member)
            kind = "svg+xml" if picture(data) == "svg" else "png"
            shown[name] = f"data:image/{kind};base64," + base64.b64encode(data).decode()
        return shown


def score(member):
    """The best picture to look at: large and coloured."""
    path = member.filename.lower()
    numbers = [int(n) for n in re.findall(r"(?<![0-9a-z])(\d{2,4})(?=x|/|@)", path)]
    size = 300 if "scalable" in path or "large" in path else min(max(numbers, default=20), 256)
    return (0 if "symbolic" in path else 1, size)

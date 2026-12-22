#!/usr/bin/env python3
"""DAW-OS Studio: brand the operating system and export a bootable ISO.

A local web page over profile.json and the branding/ folder. It changes nothing else.
Start it with scripts/studio.sh and open the address it prints.
"""
import argparse
import collections
import hmac
import json
import os
import re
import secrets
import signal
import subprocess
import tempfile
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIMIT = 10 * 1024 * 1024  # largest upload

DEFAULTS = {
    "name": "DAW-OS",
    "version": "1.0",
    "volumeId": "DAWOS",
    "fileName": "daw-os",
    "menuLabel": "Live",
    "website": "https://github.com/SannyGrooves/Nix-DAW-OS",
    "logo": "",
    "wallpaper": "",
    "bootImage": "",
}

# Tools that can be put in the system tray of the image.
TRAY = {"latencyChecker": True}

# The same rules as lib/profile.nix, which has the final word.
RULES = {
    "name": (r"[A-Za-z0-9][A-Za-z0-9 ._-]{0,31}", "letters, digits, space . _ - only, at most 32"),
    "version": (r"[A-Za-z0-9._-]{1,16}", "letters, digits . _ - only, at most 16"),
    "volumeId": (r"[A-Z0-9_-]{1,32}", "capital letters, digits _ - only, at most 32"),
    "fileName": (r"[A-Za-z0-9][A-Za-z0-9._-]{0,47}", "letters, digits . _ - only"),
    "menuLabel": (r"[A-Za-z0-9 ._-]{0,32}", "letters, digits, space . _ - only, at most 32"),
    "website": (r"(https://[A-Za-z0-9._~/-]{1,200})?", "empty, or an https:// address"),
    "logo": (r"(logo\.(png|svg))?", "upload the logo instead"),
    "wallpaper": (r"(wallpaper\.(png|jpg))?", "upload the picture instead"),
    "bootImage": (r"(bootImage\.(png|jpg))?", "upload the picture instead"),
}
ASSETS = {"logo": ("png", "svg"), "wallpaper": ("png", "jpg"), "bootImage": ("png", "jpg")}
TYPES = {"png": "image/png", "jpg": "image/jpeg", "svg": "image/svg+xml"}
HOSTNAME = r"[A-Za-z0-9]([A-Za-z0-9-]{0,14}[A-Za-z0-9])?"


class Refused(Exception):
    def __init__(self, errors):
        super().__init__(errors)
        self.errors = errors


def validate_branding(branding):
    errors = {key: "unknown setting" for key in branding if key not in RULES}
    for key, (pattern, message) in RULES.items():
        value = branding.get(key, DEFAULTS[key])
        if not isinstance(value, str) or not re.fullmatch(pattern, value):
            errors[key] = message
    return errors


def sniff(data):
    """The kind of picture, judged by its content and not its name."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    start = data[:4096].lstrip(b"\xef\xbb\xbf \t\r\n")
    if start.startswith((b"<?xml", b"<svg", b"<!--")) and b"<svg" in start:
        return "svg"
    return None


def write_atomically(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=".studio-")
    try:
        with os.fdopen(handle, "wb") as out:
            out.write(data)
        os.chmod(temporary, 0o644)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


class Project:
    def __init__(self, root):
        self.root = Path(root)
        self.profile = self.root / "profile.json"
        self.lock = threading.RLock()

    def read(self):
        data = json.loads(self.profile.read_text())
        data["branding"] = {**DEFAULTS, **data.get("branding", {})}
        return data

    def _write(self, data):
        write_atomically(self.profile, (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode())

    def save(self, changes):
        with self.lock:
            errors = {key: "this tool does not edit that" for key in changes if key not in ("name", "branding", "theme", "tray")}
            data = json.loads(self.profile.read_text())

            if "branding" in changes:
                branding = {**DEFAULTS, **data.get("branding", {}), **changes["branding"]}
                errors.update(validate_branding(branding))
                data["branding"] = branding

            if "theme" in changes:
                theme = changes["theme"]
                errors.update({key: "unknown setting" for key in theme if key not in ("mode", "accent")})
                if "mode" in theme and theme["mode"] not in ("dark", "light"):
                    errors["mode"] = "dark or light"
                if "accent" in theme and not re.fullmatch(r"#[0-9A-Fa-f]{6}", str(theme["accent"])):
                    errors["accent"] = "a colour such as #0078D4"
                data["theme"] = {**data.get("theme", {}), **theme}

            if "tray" in changes:
                tray = changes["tray"]
                if not isinstance(tray, dict):
                    errors["tray"] = "a list of tools that are on or off"
                else:
                    errors.update({key: "unknown setting" for key in tray if key not in TRAY})
                    errors.update({key: "on or off" for key in TRAY if key in tray and not isinstance(tray[key], bool)})
                    data["tray"] = {**data.get("tray", {}), **tray}

            if "name" in changes:
                if not re.fullmatch(HOSTNAME, str(changes["name"])):
                    errors["computerName"] = "letters, digits and - only, at most 16"
                data["name"] = changes["name"]

            if errors:
                raise Refused(errors)
            self._write(data)

    def _set_key(self, kind, value):
        data = json.loads(self.profile.read_text())
        data["branding"] = {**DEFAULTS, **data.get("branding", {}), kind: value}
        self._write(data)

    def set_asset(self, kind, data):
        if kind not in ASSETS:
            raise Refused({"kind": "logo, wallpaper or bootImage"})
        found = sniff(data)
        if found not in ASSETS[kind]:
            raise Refused({kind: "use a " + " or ".join(ASSETS[kind]).upper() + " picture"})
        with self.lock:
            folder = self.root / "branding"
            write_atomically(folder / f"{kind}.{found}", data)
            for other in ASSETS[kind]:
                if other != found:
                    (folder / f"{kind}.{other}").unlink(missing_ok=True)
            self._set_key(kind, f"{kind}.{found}")

    def remove_asset(self, kind):
        if kind not in ASSETS:
            raise Refused({"kind": "logo, wallpaper or bootImage"})
        with self.lock:
            for ext in ASSETS[kind]:
                (self.root / "branding" / f"{kind}.{ext}").unlink(missing_ok=True)
            self._set_key(kind, "")

    def asset(self, kind):
        if kind not in ASSETS:
            return None
        name = self.read()["branding"].get(kind, "")
        if not name or not re.fullmatch(RULES[kind][0], name):
            return None
        path = self.root / "branding" / name
        return path if path.is_file() else None

    def track(self):
        """A flake only sees files git knows about."""
        inside = subprocess.run(["git", "-C", str(self.root), "rev-parse"], capture_output=True)
        if inside.returncode != 0:
            return
        paths = [p for p in ("profile.json", "payload", "branding") if (self.root / p).exists()]
        subprocess.run(["git", "-C", str(self.root), "add", "-A", "--", *paths], capture_output=True)


class Job:
    """One build or check at a time, run as an argument list, never through a shell."""

    def __init__(self, root):
        self.root = root
        self.lock = threading.Lock()
        self.process = None
        self.kind = self.out = None
        self.code = None
        self.cancelled = False
        self.log = collections.deque(maxlen=400)

    def running(self):
        return self.process is not None and self.code is None

    def start(self, kind, argv, out=None):
        with self.lock:
            if self.running():
                return False
            self.kind, self.out, self.code, self.cancelled = kind, out, None, False
            self.log.clear()
            try:
                self.process = subprocess.Popen(
                    argv, cwd=self.root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, errors="replace", start_new_session=True,
                )
            except OSError as error:
                self.process = None
                self.log.append(f"could not start {argv[0]}: {error}")
                self.code = 127
                return True
            threading.Thread(target=self._follow, args=(self.process,), daemon=True).start()
            return True

    def _follow(self, process):
        with process.stdout:
            for line in process.stdout:
                self.log.append(line.rstrip("\n"))
        self.code = process.wait()

    def cancel(self):
        with self.lock:
            if self.running():
                self.cancelled = True
                try:
                    os.killpg(self.process.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass

    def state(self):
        return {
            "running": self.running(), "kind": self.kind, "out": self.out,
            "code": self.code, "cancelled": self.cancelled, "log": "\n".join(self.log),
        }


def default_out(root, users=Path("/mnt/c/Users")):
    """The Windows Downloads folder when running in WSL with one Windows user, else dist/."""
    found = []
    if users.is_dir():
        skip = {"Public", "Default", "Default User", "All Users"}
        found = [u / "Downloads" for u in users.iterdir() if u.name not in skip and (u / "Downloads").is_dir()]
    return str(found[0]) if len(found) == 1 else str(Path(root) / "dist")


class Handler(BaseHTTPRequestHandler):
    server_version = "daw-os-studio"

    def log_message(self, *args):
        pass  # the address holds the token; keep it out of logs

    def answer(self, status, body=b"", kind="application/json", extra=()):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for name, value in extra:
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def allowed(self):
        """Only this machine, only this page: stops other web sites from driving the tool."""
        port = self.server.server_address[1]
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        origin = self.headers.get("Origin")
        if self.headers.get("Host") not in hosts:
            return False
        if origin is not None and origin not in {f"http://{h}" for h in hosts}:
            return False
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
        given = self.headers.get("X-Studio-Token") or query.get("token", [""])[0]
        return hmac.compare_digest(given.encode(), self.server.token.encode())

    def body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length > LIMIT:
            return None
        return self.rfile.read(length)

    def handle_one(self, method):
        if not self.allowed():
            return self.answer(403, {"errors": {"access": "open the address the tool printed"}})
        path = urllib.parse.urlsplit(self.path).path
        project, job = self.server.project, self.server.job
        data = b""
        if method in ("PUT", "POST"):
            data = self.body()
            if data is None:
                self.close_connection = True
                return self.answer(413, {"errors": {"file": "larger than 10 MB"}})
        try:
            if method == "GET" and path == "/":
                return self.answer(200, (HERE / "static" / "index.html").read_bytes(), "text/html; charset=utf-8")
            if method == "GET" and path == "/api/state":
                profile = project.read()
                return self.answer(200, {
                    "branding": profile["branding"],
                    "theme": {"mode": "dark", "accent": "#0078D4", **profile.get("theme", {})},
                    "name": profile.get("name", "daw-os"),
                    "tray": {**TRAY, **profile.get("tray", {})},
                    "defaultOut": default_out(project.root),
                    "job": job.state(),
                })
            if method == "GET" and path.startswith("/asset/"):
                found = project.asset(path.removeprefix("/asset/"))
                if not found:
                    return self.answer(404, {})
                # An SVG opened by itself must not be able to run script here.
                sandbox = [("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; sandbox")]
                return self.answer(200, found.read_bytes(), TYPES[found.suffix[1:]], sandbox)
            if method == "PUT" and path == "/api/profile":
                project.save(json.loads(data))
                return self.answer(200, {})
            if method in ("POST", "DELETE") and path.startswith("/api/asset/"):
                kind = path.removeprefix("/api/asset/")
                project.set_asset(kind, data) if method == "POST" else project.remove_asset(kind)
                return self.answer(200, {})
            if method == "GET" and path == "/api/job":
                return self.answer(200, job.state())
            if method == "POST" and path == "/api/job/cancel":
                job.cancel()
                return self.answer(200, {})
            if method == "POST" and path == "/api/check":
                return self.begin("check", self.server.check_command, None)
            if method == "POST" and path == "/api/export":
                out = str(json.loads(data).get("out", ""))
                if not os.path.isabs(out):
                    raise Refused({"out": "give a full folder path, such as /home/you/isos"})
                return self.begin("export", self.server.export_command(out), out)
            return self.answer(404, {})
        except Refused as error:
            return self.answer(400, {"errors": error.errors})
        except (ValueError, AttributeError) as error:  # bad JSON, or not an object
            return self.answer(400, {"errors": {"request": str(error)}})

    def begin(self, kind, argv, out):
        if self.server.job.running():
            return self.answer(409, {"errors": {"job": "something is already running"}})
        self.server.project.track()
        if not self.server.job.start(kind, argv, out):
            return self.answer(409, {"errors": {"job": "something is already running"}})
        return self.answer(202, {})

    def do_GET(self):
        self.handle_one("GET")

    def do_PUT(self):
        self.handle_one("PUT")

    def do_POST(self):
        self.handle_one("POST")

    def do_DELETE(self):
        self.handle_one("DELETE")


CHECK = ["nix", "--extra-experimental-features", "nix-command flakes",
         "eval", "--raw", ".#packages.x86_64-linux.iso.drvPath"]


def make_server(root, token, port=8642, check_command=None, export_command=None):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    server.token = token
    server.project = Project(root)
    server.job = Job(Path(root))
    server.check_command = check_command or CHECK
    server.export_command = export_command or (lambda out: ["bash", "scripts/build-iso.sh", out])
    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", type=int, default=8642)
    parser.add_argument("--project", default=str(HERE.parents[1]), help="folder that holds profile.json")
    args = parser.parse_args()
    server = make_server(args.project, secrets.token_urlsafe(18), args.port)
    print(f"Open in your browser:  http://127.0.0.1:{server.server_address[1]}/?token={server.token}")
    print("Press Ctrl+C to stop.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.job.cancel()
        server.server_close()


if __name__ == "__main__":
    main()

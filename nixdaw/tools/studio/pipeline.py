#!/usr/bin/env python3
"""The builder's long jobs. The page starts these; they also work from a terminal.

    python3 tools/studio/pipeline.py preview
    python3 tools/studio/pipeline.py export --out FOLDER [--test full|quick|none]
    python3 tools/studio/pipeline.py update [--test full|quick|none]
    python3 tools/studio/pipeline.py clean --keep 3 --yes

Run it from the folder that holds profile.json. Lines that start with "::" are progress
for the page.
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import builder  # noqa: E402
import building  # noqa: E402
import compat  # noqa: E402
import folders  # noqa: E402
import history  # noqa: E402
import packages  # noqa: E402
import progress  # noqa: E402
import rules  # noqa: E402

NIX = ["nix", "--extra-experimental-features", "nix-command flakes", "--no-warn-dirty"]
GIB = 1024 ** 3
STORE_NEEDS = 22 * GIB  # first build: 4.8 GiB of downloads, 17 GiB unpacked, an ISO of 4.5
OUT_NEEDS = 5 * GIB
IMAGE_NEEDS = 45 * GIB  # the system, and twice the disk with it
IMAGES = {"raw-efi": ("img", 25 * GIB), "hyperv": ("vhdx", 25 * GIB), "virtualbox": ("ova", 12 * GIB)}  # file ending, room for a copy
BLOCKED = 3  # exit code: the boot test failed, so nothing was exported
CONFLICT = 5  # exit code: settings that do not go together, and nobody said to go on
EXISTS = 4  # exit code: there is an ISO with that name, and nobody said to replace it

HEAVY = {
    "the Linux kernel": r"(?<!-initrd)-linux-[0-9][0-9.]*(-rt[0-9]*)?\.drv$",
    "Firefox": r"-firefox-unwrapped-",
    "Chromium": r"-chromium-unwrapped-|-qtwebengine-[0-9]",
    "Wine": r"-wine[a-zA-Z0-9]*-[0-9]",
    "a compiler (LLVM, GCC or Rust)": r"-(llvm|clang|gcc|rustc)-[0-9][0-9.]*\.drv$",
    "Ardour": r"-ardour-[0-9]",
    "NVIDIA's older driver": r"-nvidia-kernel-modules-",
}


class Failed(Exception):
    def __init__(self, message, code=1, field=None):
        super().__init__(message)
        self.code = code
        self.field = field  # the setting that is wrong, when that is known


def tell(**message):
    print("::" + json.dumps(message), flush=True)


def step(name, state, note=""):
    tell(step=name, state=state, note=note)


def run(argv, **options):
    """Run a command and show its output. Returns the exit code."""
    return subprocess.run(argv, **options).returncode


def output(argv, **options):
    done = subprocess.run(argv, capture_output=True, text=True, **options)
    if done.returncode != 0:
        print(done.stderr.strip(), flush=True)
        raise failed(done.stderr)
    return done.stdout.strip()


def in_custom(text):
    """What NixOS says about a mistake in payload/custom.nix, without its long paths. None when it is about something else."""
    found = re.split(r"^\s*error:", text or "", flags=re.M)[-1]
    if not re.search(r"/payload/custom\.nix\b", found):
        return None
    place = re.search(r"\n\s*at \S*/payload/custom\.nix:(\d+):\d+:", found)
    if place:  # then Nix quotes the line itself, but only a few characters of it are of use here
        hint = re.search(r"^\s*(Did you mean [^\n]+)", found, re.M)
        return f"Line {place[1]}: {found[:place.start()].strip()}." + (f" {hint[1]}" if hint else "")
    if "does not exist" in found:  # what the option was set to does not help
        found = re.sub(r" Definition values:.*?(?=\n\s*\n|\Z)", "", found, flags=re.S)
    found = re.sub(r"[`'\"]?/nix/store/[a-z0-9]{32}-source/(?:payload/)?([^\s'`\"]+)[`'\"]?", r"\1", found)
    return re.sub(r"\n\s*\n", "\n", "\n".join(line.strip() for line in found.strip().splitlines()))[:1500]


def failed(text):
    own = in_custom(text)
    return Failed("Your own NixOS settings have a mistake. " + own, field="customModule") if own else Failed(explain(text))


def explain(text):
    """A plain sentence for the messages Nix gives most."""
    refused = re.search(r"Failed assertions:\s*\n((?:.*\n?)+)", text or "")
    if refused:
        return "NixOS does not accept this combination: " + " ".join(refused[1].split())[:600]
    for pattern, answer in (
        (r"profile\.json: no package named ([^\s'\"]+)", r"There is no package named \1. Search for the right name under Linux programs."),
        (r"profile\.json: ([^\n]+)", r"\1."),
        (r"[Uu]nfree licen[sc]e", "One of the packages is proprietary. Allow proprietary packages under Linux programs, or remove it."),
        (r"No space left on device", "The disk is full. Use Clean up under Maintain, or free some space."),
        (r"payload/([^\s'\"]+)' does not exist", r"The program \1 is in the list, but its file is missing. Add it again."),
        (r"plug-in installer (\S+) is missing", r"The plug-in installer \1 is in the list, but its file is missing. Add it again."),
        (r"unused option", "A kernel option cannot be used in this combination."),
        (r"unable to download|Could not resolve host", "A download failed. Check the internet connection and try again."),
    ):
        found = re.search(pattern, text or "")
        if found:
            return found.expand(answer)
    return "Nix stopped with an error. The last lines of the log say why."


def track(project):
    """A flake inside a git repository only sees files that git knows."""
    if run(["git", "-C", str(project), "rev-parse"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) != 0:
        return
    paths = [p for p in ("profile.json", "payload", "branding") if (project / p).exists()]
    if run(["git", "-C", str(project), "add", "-A", "--", *paths]) != 0:
        raise Failed("Git could not add your files. Is another Git program busy in this folder?")


def plugin_files(project):
    """What is outside git and goes on the image: imported icons, VST folders and plug-in installers."""
    profile = json.loads((project / "profile.json").read_text())
    icons = profile.get("icons", {})
    found = [(project / "payload" / "icons" / "icons.zip", icons["sha256"])] if icons.get("set") == "import" else []
    found += [(project / "payload" / "plugins" / p["file"], p["sha256"]) for p in folders.used(profile)]
    if profile.get("windows", {}).get("enable") is False:
        return found
    return found + [(project / "payload" / "plugins" / p["file"], p["sha256"]) for p in profile.get("plugins", [])]


def plugin_bytes(project):
    return sum(folders.size(path) if path.is_dir() else path.stat().st_size for path, _ in plugin_files(project) if path.exists())


def store_plugins(project):
    """Hand the installers to Nix. They are not in git, so a build cannot find them itself."""
    files = plugin_files(project)
    if not files:
        return
    step("plugins", "running")
    named = {p["file"] for p in json.loads((project / "profile.json").read_text()).get("pluginFolders", [])}
    for number, (file, sha256) in enumerate(files):
        tell(progress={"step": "plugins", "percent": number * 100 // len(files), "text": file.name})
        whole = ["--recursive"] if file.is_dir() or file.name in named else []
        path = output(["nix-store", "--print-fixed-path", *whole, "sha256", sha256, file.name])
        if run(["nix-store", "--check-validity", path], stderr=subprocess.DEVNULL) == 0:
            continue
        what = "folder" if whole else "file"
        if not file.exists():
            raise Failed(f"The {what} {file.name} is in the settings, but it is missing. Add it again.")
        if output(["nix-store", "--add-fixed", *whole, "sha256", str(file)]) != path:
            raise Failed(f"The {what} {file.name} changed after you added it. Add it again.")
    step("plugins", "done", f"{len(files)} files")


def commit(project):
    done = subprocess.run(["git", "-C", str(project), "rev-parse", "HEAD"], capture_output=True, text=True)
    return done.stdout.strip() if done.returncode == 0 else None


def free(path):
    path = Path(path)
    while not path.exists():
        path = path.parent
    return shutil.disk_usage(path).free


def own_cache(project):
    """Say so when Nix will not use your cache. It does not stop, and its own warning is easily missed."""
    cache = building.read(project)["cache"]
    if not cache:
        return
    done = subprocess.run([*NIX, "store", "info", "--json"], capture_output=True, text=True)
    try:
        trusted = json.loads(done.stdout).get("trusted")
    except (ValueError, AttributeError):
        trusted = None
    if trusted in (0, False):
        print(f"Nix does not use your own cache, {cache}, because you may not add one. Put \"trusted-users = root {os.environ.get('USER', 'YOUR-NAME')}\" in "
              "/etc/nix/nix.conf and start nix-daemon again. Until then everything is compiled here.", flush=True)


def preflight(out=None, store=Path("/nix/store"), extra=0, build_needs=None, out_needs=None):
    step("preflight", "running")
    if not shutil.which("nix"):
        raise Failed("Nix is not installed. See docs/01-setup-windows11.md.")
    print(output([*NIX, "--version"]), flush=True)
    room = free(store)
    needs = (out_needs or OUT_NEEDS) + extra
    here = (build_needs or OUT_NEEDS) + 2 * extra  # the installers themselves, and the ISO they are in
    if room < here:
        raise Failed(f"Only {room / GIB:.0f} GiB free for building. This needs {here / GIB:.0f}. Use Clean up under Maintain.")
    note = "" if room > STORE_NEEDS else f"{room / GIB:.0f} GiB free; a first build uses about 22"
    if out is not None:
        try:
            out.mkdir(parents=True, exist_ok=True)
            probe = out / ".daw-os-write-test"
            probe.write_bytes(b"")
            probe.unlink()
        except OSError as error:
            raise Failed(f"Cannot write to {out}: {error.strerror}.")
        if free(out) < needs:
            raise Failed(f"Only {free(out) / GIB:.1f} GiB free in {out}. This needs about {needs / GIB:.0f}.")
    step("preflight", "done", note)


WORDS = {"stop": "Stops the build", "broken": "Does not work", "advice": "Advice"}


def accepted_file(project):
    return project / ".studio" / "accepted-advice.json"


def conflicts(project, anyway=False, ask=False, target="iso"):
    """Look for settings that do not go together, with advice for each. This stops the job when one of them
    stops the build or cannot work, whatever the options say, and with `ask` also at new advice. `anyway`
    goes on after advice, and does not ask the same again."""
    step("compat", "running")
    found = compat.quick(project, target=target)
    try:
        found += compat.deep(project)
    except ValueError as problem:
        # A missing file stops NixOS here too, and is in the list with a better text.
        if not any(one["level"] == "stop" for one in found):
            raise failed(str(problem)) from problem
    try:
        accepted = json.loads(accepted_file(project).read_text())
    except (OSError, ValueError):
        accepted = []
    advice = [one["id"] for one in found if one["level"] == "advice"]
    # Advice that no longer fits is forgotten, so that it comes back when the setting does.
    known = [name for name in advice if anyway or name in accepted]
    if known != accepted:
        accepted_file(project).parent.mkdir(exist_ok=True)
        write(accepted_file(project), json.dumps(known))
    stops = [one for one in found if one["level"] != "advice"]
    new = [one for one in found if one["level"] == "advice" and one["id"] not in known]
    for one in stops + new:
        print(f"{WORDS[one['level']]} ({one['code']}): {one['title']}. {one['text']}"
              + (f" What you can do: {' / '.join(fix['label'] for fix in one['fixes'])}." if one["fixes"] else ""), flush=True)
    if stops or ask and new:
        tell(compat=stops + new)
        step("compat", "failed", f"{len(stops)} to repair, {len(new)} to look at")
        raise Failed("These settings do not go together: " + "; ".join(one["title"] for one in stops) + "." if stops
                     else "Nothing was built yet. Read the advice first.", CONFLICT)
    if new:
        tell(compat=new)
    step("compat", "done", "" if not found else f"{len(found)} known")


def check(project):
    step("check", "running")
    path = output([*NIX, "eval", "--raw", ".#packages.x86_64-linux.iso.drvPath"], cwd=project)
    step("check", "done")
    return path


def read_dry_run(text):
    """What `nix build --dry-run` says, as numbers."""
    build = re.search(r"(\d+) derivations will be built", text) or re.search(r"(this) derivation will be built", text)
    fetch = re.search(r"([\d.]+ [KMG]iB) download, ([\d.]+ [KMG]iB) unpacked", text)
    listed = re.findall(r"^\s+(/nix/store/\S+\.drv)$", text, re.M)
    heavy = [name for name, pattern in HEAVY.items() if any(re.search(pattern, path) for path in listed)]
    return {
        "build": 0 if not build else 1 if build.group(1) == "this" else int(build.group(1)),
        "download": fetch.group(1) if fetch else "0 MiB",
        "unpacked": fetch.group(2) if fetch else "0 MiB",
        "heavy": heavy,
    }


def preview(project):
    track(project)
    conflicts(project)
    check(project)
    own_cache(project)
    step("preview", "running")
    done = subprocess.run([*NIX, "build", ".#iso", "--dry-run", "--no-link", *building.options(project)], cwd=project, capture_output=True, text=True)
    if done.returncode != 0:
        print(done.stderr, flush=True)
        raise failed(done.stderr)
    result = read_dry_run(done.stderr)
    result["free"] = free("/nix/store")
    print(f"To download: {result['download']} ({result['unpacked']} unpacked). To build here: {result['build']} small parts.")
    for name in result["heavy"]:
        print(f"This compiles {name}, which can take hours.")
    step("preview", "done")
    tell(result=result)


def build(project, target="iso", link="result-iso", options=None, wanted="iso/*.iso"):
    options = building.options(project) if options is None else options
    step("build", "running")
    process = subprocess.Popen([*NIX, "build", f".#{target}", "-o", link, "--log-format", "internal-json", *options],
                               cwd=project, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    tail, watch = [], progress.Build()
    for line in process.stdout:
        for text in watch.read(line):
            print(text, flush=True)
            tail = (tail + [text + "\n"])[-60:]
        now = watch.changed()
        if now:
            tell(progress={"step": "build", **now})
    if process.wait() != 0:
        raise failed("".join(tail))
    found = sorted((project / link).glob(wanted))
    if len(found) != 1:
        raise Failed("The build ended, but there is no image in it.")
    step("build", "done")
    return found[0].resolve()


def lost_libraries(project):
    """Say which Linux plug-ins of the VST folders ask for a library that DAW-OS does not have. The ISO is made anyway."""
    if not any(entry["linux"] for entry in json.loads((project / "profile.json").read_text()).get("pluginFolders", [])):
        return {}
    done = subprocess.run([*NIX, "build", ".#plugin-libraries", "--no-link", "--print-out-paths", *building.options(project)], cwd=project, capture_output=True, text=True)
    try:
        lost = json.loads(Path(done.stdout.strip()).read_text())
    except (OSError, ValueError):
        print("The libraries of the plug-ins could not be checked.", flush=True)
        return {}
    for plugin, names in lost.items():
        print(f"{plugin} may not load: DAW-OS does not have {', '.join(names)}.", flush=True)
    return lost


def largest(project, count=20):
    """The parts of the system that take the most space, unpacked: [["name", bytes], ...]."""
    system = subprocess.run([*NIX, "eval", "--raw", ".#nixosConfigurations.iso.config.system.build.toplevel.outPath"],
                            cwd=project, capture_output=True, text=True)
    listed = subprocess.run([*NIX, "path-info", "--recursive", "--size", system.stdout.strip()], capture_output=True, text=True) \
        if system.returncode == 0 else system
    if listed.returncode != 0:
        print("The largest parts could not be listed.", flush=True)  # the ISO itself is fine
        return []
    return read_sizes(listed.stdout, count)


def software(project, target):
    """The list of all software beside the ISO, in the format CycloneDX. The ISO is fine without it."""
    system = subprocess.run([*NIX, "eval", "--raw", ".#nixosConfigurations.iso.config.system.build.toplevel.outPath"],
                            cwd=project, capture_output=True, text=True).stdout.strip()
    done = subprocess.run([sys.executable, str(project / "scripts/software_list.py"), system, "--format", "cyclonedx"],
                          cwd=project, capture_output=True, text=True)
    if done.returncode != 0 or not done.stdout.startswith("{"):
        print("The list of all software could not be made.", flush=True)
        return
    write(target.with_name(target.name + ".cdx.json"), done.stdout)


def read_sizes(text, count):
    found = re.findall(r"^/nix/store/[a-z0-9]{32}-(\S+)\s+(\d+)$", text, re.M)
    return [[name, int(size)] for name, size in sorted(found, key=lambda part: -int(part[1]))[:count]]


def tested_file(project, iso):
    return project / ".studio" / "tests" / (iso.parts[3] if iso.parts[:3] == ("/", "nix", "store") else iso.name) / "result.json"


def start_plan(project):
    """Which entries of the start menu the test starts: the main one, the others, and the names of those it cannot.

    NVIDIA's own driver needs a real card. When the first entry has it, the one with safe graphics is the main one."""
    profile = rules.complete(json.loads((project / "profile.json").read_text()))
    menu = list(enumerate(rules.menu(profile), 1))
    skipped = [entry["name"] for _, entry in menu if rules.nvidia(profile, entry)]
    others = [(number, entry) for number, entry in menu if not rules.nvidia(profile, entry)]
    if not rules.nvidia(profile):
        return None, others, skipped
    main = next(number for number, entry in others if "nomodeset" in entry.get("parameters", []))
    return main, [(number, entry) for number, entry in others if number != main], ["the first entry", *skipped]


def boot_test(project, iso, kind, override=False):
    """Start the ISO that will be exported, in an emulator. Returns the entry for the record."""
    if kind == "none":
        step("test", "skipped", "not tested")
        return {"run": False, "kind": "none", "passed": 0, "failed": 0, "overridden": False}
    step("test", "running")
    file = tested_file(project, iso)
    result = None
    if file.is_file():
        earlier = json.loads(file.read_text())
        # The same image was tested before. A quick test does not count as a full one.
        if (kind == "quick" or not earlier["quick"]) and (override or not earlier["failed"]):
            result = earlier
            print("This exact image was tested before; using that result.", flush=True)
    if result is None:
        file.parent.mkdir(parents=True, exist_ok=True)
        file.unlink(missing_ok=True)
        ovmf = output([*NIX, "build", ".#ovmf", "--no-link", "--print-out-paths"], cwd=project).split()[0]
        qemu = output([*NIX, "build", ".#qemu", "--no-link", "--print-out-paths"], cwd=project).split()[0]
        argv = [sys.executable, "tests/smoke.py", str(iso), "--ovmf", ovmf, "--qemu", f"{qemu}/bin/qemu-system-x86_64",
                "--out"]
        done = 0

        def start(out, part, *options):
            nonlocal done
            part.unlink(missing_ok=True)
            with subprocess.Popen([*argv, str(out), "--result", str(part), *options], cwd=project, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True, errors="replace") as process:
                for line in process.stdout:
                    print(line, end="", flush=True)
                    if line.startswith("["):
                        done += 1
                        tell(progress={"step": "test", "text": f"{done} checks done. Last: {line[7:60].split(':')[0].strip()}"})
            if not part.is_file():
                raise Failed("The boot test stopped before it had a result.")
            return json.loads(part.read_text())

        whole = file.with_name("whole.json")
        main, others, skipped = start_plan(project)
        if skipped:
            print(f"Not started here, because NVIDIA's driver needs a real card: {', '.join(skipped)}.", flush=True)
        result = start(file.parent, whole, *(["--quick"] if kind == "quick" else []), *(["--entry", str(main)] if main else []))
        result["notStarted"] = skipped
        if kind == "full":  # then every other entry of the start menu has to start as well
            for number, entry in others:
                print(f"== Start entry {number}: {entry['name']}", flush=True)
                extra = start(file.parent / f"entry-{number}", file.with_name(f"entry-{number}.json"), "--quick", "--entry", str(number))
                result["checks"] += [{**c, "name": f"{entry['name']}: {c['name']}"} for c in extra["checks"]]
                result["passed"], result["failed"] = result["passed"] + extra["passed"], result["failed"] + extra["failed"]
        write(file, json.dumps(result, indent=2))
    failed = [c["name"] for c in result["checks"] if not c["ok"]]
    if failed and not override:
        step("test", "failed", f"{len(failed)} of {len(result['checks'])} checks failed")
        tell(blocked=failed, screenshots=str(file.parent))
        own = json.loads((project / "profile.json").read_text()).get("customModule")
        raise Failed("The boot test failed, so nothing was exported: " + "; ".join(failed[:5]) + "."
                     + (" Your own NixOS settings can be the reason. If they change this on purpose, export anyway." if own else ""), BLOCKED)
    note = f"{result['passed']} of {len(result['checks'])} checks passed"
    if result.get("notStarted"):
        note += f"; try on a PC with an NVIDIA card: {', '.join(result['notStarted'])}"
    step("test", "done", note + (", exported anyway" if failed else ""))
    return {"run": True, "kind": "quick" if result["quick"] else "full", "firmware": result["firmware"],
            "passed": result["passed"], "failed": result["failed"], "failedChecks": failed, "overridden": bool(failed),
            "notStarted": result.get("notStarted", [])}


def copy_checked(source, target):
    """Copy under a temporary name, read it back, then rename. Returns SHA-256 and size."""
    part = target.with_name(target.name + ".part")
    total, seen = max(1, source.stat().st_size), 0

    def moved(count, what):
        nonlocal seen
        before, seen = seen, seen + count
        if seen * 50 // total != before * 50 // total:
            tell(progress={"step": "publish", "percent": min(100, seen * 50 // total), "text": what})

    try:
        digest = hashlib.sha256()
        with open(source, "rb") as src, open(part, "wb") as dst:
            while chunk := src.read(8 << 20):
                digest.update(chunk)
                dst.write(chunk)
                moved(len(chunk), f"copying {total / GIB:.1f} GiB")
            dst.flush()
            os.fsync(dst.fileno())
        again = hashlib.sha256()
        with open(part, "rb") as src:
            while chunk := src.read(8 << 20):
                again.update(chunk)
                moved(len(chunk), "reading it back to compare")
        if again.digest() != digest.digest():
            raise Failed("The copy differs from the built image. Check the disk, then try again.")
        os.replace(part, target)
    except OSError as error:
        raise Failed(f"The image could not be copied: {error.strerror}.")
    finally:
        part.unlink(missing_ok=True)
    return digest.hexdigest(), target.stat().st_size


def write(path, text):
    temporary = path.with_name(path.name + ".part")
    try:
        temporary.write_text(text)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def iso_name(project):
    """The name the ISO will get, as in hosts/iso.nix."""
    branding = rules.complete(json.loads((project / "profile.json").read_text()))["branding"]
    return f"{branding['fileName']}-{branding['version']}-x86_64.iso"


def earlier(target):
    """What to say of an ISO that is in the way, or None when there is none."""
    if not target.exists():
        return None
    made = datetime.datetime.fromtimestamp(target.stat().st_mtime)
    return f"{target.name} is in that folder already. It is an earlier one, of {made.day} {made:%B %Y at %H:%M}"


def export(project, out, test, override, replace, anyway=False, ask=False):
    """The finished ISO in a folder. An earlier one with the same name is easily taken for the new one."""
    try:
        export_steps(project, out, test, override, replace, anyway, ask)
    except Failed as problem:
        old = earlier(out / iso_name(project)) if problem.code not in (EXISTS, CONFLICT) else None
        raise Failed(f"{problem} {old}, without your changes." if old else str(problem), problem.code, problem.field) from problem


def refuse_existing(target, replace):
    if target.exists() and not replace:
        tell(exists=str(target))
        raise Failed(f"{earlier(target)}, so nothing was exported. Replace it, or give a new version number.", EXISTS)


def export_steps(project, out, test, override, replace, anyway, ask):
    # Before the build, which can take an hour.
    refuse_existing(out / iso_name(project), replace)
    own_cache(project)
    preflight(out, extra=plugin_bytes(project))
    step("save", "running")
    track(project)
    step("save", "done")
    conflicts(project, anyway, ask)
    check(project)
    store_plugins(project)
    iso = build(project)
    lost = lost_libraries(project)
    target = out / iso.name
    refuse_existing(target, replace)
    # The profile as it was built, in case someone saves during the test.
    profile = json.loads((project / "profile.json").read_text())
    outcome = boot_test(project, iso, test, override)
    step("publish", "running")
    sha256, size = copy_checked(iso, target)
    step("publish", "done")
    step("record", "running")
    release = packages.locked(project)
    record = {
        "iso": target.name, "sha256": sha256, "bytes": size,
        "built": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "builder": builder.version(project),
        "nixpkgs": release.get("name"), "nixpkgsRev": release.get("revision"),
        "projectCommit": commit(project), "profile": profile, "test": outcome, "largest": largest(project),
    }
    write(out / f"{target.name}.sha256", f"{sha256}  {target.name}\n")
    write(out / f"{target.name}.json", json.dumps(record, indent=2, ensure_ascii=False) + "\n")
    software(project, target)
    history.add(project, "export", record, folder=str(out))
    step("record", "done")
    print(f"ISO:      {target}\nChecksum: {target}.sha256\nRecord:   {target}.json", flush=True)
    tell(result={"iso": str(target), "sha256": sha256, "bytes": size, "test": outcome, "largest": record["largest"], "libraries": lost})


def image_name(project, kind):
    """The name a disk image will get, as in hosts/image.nix."""
    return iso_name(project).removesuffix("x86_64.iso") + f"{kind}.{IMAGES[kind][0]}"


def disk_image(project, kind, out, replace, anyway=False, ask=False):
    """A disk that starts right away, without an installation. NixOS makes it inside a virtual computer."""
    ending, room = IMAGES[kind]
    target = out / image_name(project, kind)
    refuse_existing(target, replace)
    if not os.access("/dev/kvm", os.R_OK | os.W_OK):
        raise Failed("A disk image is made inside a virtual computer, and this computer does not allow one here (/dev/kvm). "
                     "In Windows 11, WSL allows it when virtualization is on in the BIOS. In Linux, your user must be in the group kvm.")
    own_cache(project)
    preflight(out, extra=plugin_bytes(project), build_needs=IMAGE_NEEDS, out_needs=room)
    step("save", "running")
    track(project)
    step("save", "done")
    conflicts(project, anyway, ask, "image")
    step("check", "running")
    output([*NIX, "eval", "--raw", f".#packages.x86_64-linux.image-{kind}.drvPath"], cwd=project)
    step("check", "done")
    store_plugins(project)
    made = build(project, target=f"image-{kind}", link="result-image", wanted=f"*.{ending}")
    lost = lost_libraries(project)
    refuse_existing(target, replace)
    step("publish", "running")
    sha256, size = copy_checked(made, target)
    write(out / f"{target.name}.sha256", f"{sha256}  {target.name}\n")
    step("publish", "done")
    print(f"Image:    {target}\nChecksum: {target}.sha256", flush=True)
    tell(result={"image": str(target), "kind": kind, "sha256": sha256, "bytes": size, "libraries": lost})


def candidate_folder(project):
    return project / ".studio" / "candidate"


def update(project, test):
    """Newer packages in a copy of the project. The project itself does not change."""
    preflight()
    store_plugins(project)
    folder = candidate_folder(project)
    if folder.exists():
        shutil.rmtree(folder)
    step("lock", "running")
    shutil.copytree(project, folder, symlinks=True, ignore=shutil.ignore_patterns(
        ".studio", ".git", "plugins", "profiles", "result*", "dist", "test-output", "__pycache__", "*.iso"))
    if run([*NIX, "flake", "update", "--flake", f"path:{folder}"]) != 0:
        raise Failed("Nix could not look for newer packages. Check the internet connection.")
    before, after = packages.locked(project), packages.locked(folder)
    if (project / "flake.lock").read_bytes() == (folder / "flake.lock").read_bytes():
        shutil.rmtree(folder)
        step("lock", "done", "nothing newer")
        tell(result={"newer": False})
        return
    step("lock", "done", f"{before.get('name')} to {after.get('name')}")

    def system(where):
        return output([*NIX, "build", f"path:{where}#nixosConfigurations.iso.config.system.build.toplevel",
                       "--no-link", "--print-out-paths", *building.options(project)])

    step("compare", "running")
    changes = output([*NIX, "store", "diff-closures", system(project), system(folder)])
    changes = re.sub(r"\x1b\[[0-9;]*m", "", changes).splitlines()
    print("\n".join(changes), flush=True)
    step("compare", "done", f"{len(changes)} packages changed")
    iso = build(folder, options=building.options(project))  # the copy has no .studio
    outcome = boot_test(project, iso, test, override=True)  # a failure is shown, not hidden
    result = {"newer": True, "from": before, "to": after, "changes": changes, "test": outcome}
    write(folder / "candidate.json", json.dumps(result))
    tell(result=result)


def keep(project):
    folder = candidate_folder(project)
    if not (folder / "candidate.json").is_file():
        raise Failed("There is no update to keep.")
    details = json.loads((folder / "candidate.json").read_text())
    history.add(project, "before update", {"nixpkgs": packages.locked(project).get("name")})
    write(project / "flake.lock", (folder / "flake.lock").read_text())
    shutil.rmtree(folder)
    return details


def discard(project):
    shutil.rmtree(candidate_folder(project), ignore_errors=True)


def clean(project, keep_isos, yes):
    old = history.old_isos(project, keep_isos)
    for file in old:
        print(f"old ISO: {file} ({file.stat().st_size / GIB:.1f} GiB)")
    if not yes:
        print("Nothing removed. Add --yes to remove these and unused files of Nix.")
        return
    before = free("/nix/store")
    step("clean", "running")
    for file in old:
        for path in (file, file.with_name(file.name + ".sha256"), file.with_name(file.name + ".json"), file.with_name(file.name + ".cdx.json")):
            path.unlink(missing_ok=True)
    for link in project.glob("result*"):
        if link.is_symlink():
            link.unlink()
    if run([*NIX, "store", "gc"]) != 0:
        raise Failed("Nix could not clean up. The last lines of the log say why.")
    gained = max(0, free("/nix/store") - before)
    step("clean", "done", f"{gained / GIB:.1f} GiB freed")
    tell(result={"isos": [str(f) for f in old], "freed": gained})


def main():
    # Stop, from the page or Ctrl+C, must still run the clean-up of half-written files.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--project", type=Path, default=Path.cwd())
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="are the settings valid?")
    commands.add_parser("plugins", help="hand the plug-in installers to Nix, before a build by hand")
    commands.add_parser("preview", help="what would a build download and compile?")
    sub = commands.add_parser("export", help="build, test and copy the ISO")
    sub.add_argument("--out", type=Path, default=Path("dist"))
    sub.add_argument("--test", choices=("full", "quick", "none"), default="full")
    sub.add_argument("--override", action="store_true", help="export even when the boot test fails")
    sub.add_argument("--replace", action="store_true", help="replace an ISO with the same name")
    sub = commands.add_parser("image", help="build a disk that starts without an installation")
    sub.add_argument("--kind", choices=IMAGES, required=True)
    sub.add_argument("--out", type=Path, default=Path("dist"))
    sub.add_argument("--replace", action="store_true", help="replace an image with the same name")
    for sub in (commands.choices["export"], commands.choices["image"]):
        sub.add_argument("--anyway", action="store_true", help="go on after advice; settings that cannot work together still stop the build")
        sub.add_argument("--ask", action="store_true", help="stop at new advice too, before anything is built")
    sub = commands.add_parser("update", help="try newer packages without changing the project")
    sub.add_argument("--test", choices=("full", "quick", "none"), default="full")
    commands.add_parser("keep", help="keep the update that was tried")
    commands.add_parser("discard", help="throw it away")
    sub = commands.add_parser("clean", help="remove old ISO files and unused files of Nix")
    sub.add_argument("--keep", type=int, default=3)
    sub.add_argument("--yes", action="store_true")
    args = parser.parse_args()
    project = args.project.resolve()
    try:
        if args.command == "check":
            track(project)
            conflicts(project)
            check(project)
        elif args.command == "plugins":
            store_plugins(project)
        elif args.command == "preview":
            preview(project)
        elif args.command == "export":
            export(project, (project / args.out).resolve(), args.test, args.override, args.replace, args.anyway, args.ask)
        elif args.command == "image":
            disk_image(project, args.kind, (project / args.out).resolve(), args.replace, args.anyway, args.ask)
        elif args.command == "update":
            track(project)
            update(project, args.test)
        elif args.command == "keep":
            keep(project)
        elif args.command == "discard":
            discard(project)
        elif args.command == "clean":
            clean(project, args.keep, args.yes)
    except Failed as error:
        tell(error=str(error), **({"field": error.field} if error.field else {}))
        print(str(error), file=sys.stderr, flush=True)
        return error.code
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Boot the test ISO in QEMU (UEFI), check the system through the serial console, take screenshots.

    python3 tests/smoke.py result/iso/NAME.iso --ovmf DIR [--qemu PATH] [--out DIR]

Works with the release ISO too: the emulator asks systemd, through the firmware tables,
for a login on the serial port. A real computer never gets that request. The ISO from
`nix build .#iso-test` also carries a stand-in for a Windows DAW, so it runs more checks.
What is checked follows profile.json.
Uses the Python standard library only.
"""

import argparse
import codecs
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "studio"))
import rules  # noqa: E402  (what profile.json may hold, and its defaults)


class Serial:
    def __init__(self, path, log):
        self.sock = socket.socket(socket.AF_UNIX)
        self.sock.connect(path)
        self.sock.settimeout(1)
        self.buf = ""
        # A serial line delivers a byte or two at a time; do not decode half a character.
        self.decoder = codecs.getincrementaldecoder("utf-8")("replace")
        self.log = open(log, "w", encoding="utf-8", errors="replace")

    def read_until(self, pattern, timeout):
        end = time.time() + timeout
        while time.time() < end:
            m = re.search(pattern, self.buf)
            if m:
                out, self.buf = self.buf[: m.end()], self.buf[m.end() :]
                return out
            try:
                raw = self.sock.recv(4096)
            except TimeoutError:
                continue
            if not raw:
                raise RuntimeError("QEMU closed the serial line")
            data = self.decoder.decode(raw)
            self.log.write(data)
            self.log.flush()
            self.buf += data
        raise TimeoutError(f"no {pattern!r} within {timeout}s")

    def send(self, text):
        # The guest UART has a small buffer; feed it in pieces.
        data = text.encode()
        for i in range(0, len(data), 32):
            self.sock.sendall(data[i : i + 32])
            time.sleep(0.05)

    def run(self, command, timeout=120):
        """Run a shell command; return (exit status, output)."""
        self.counter = getattr(self, "counter", 0) + 1
        tag = f"@@{self.counter}@@"
        # The tag is split in the typed line, so the echo of the command never matches it.
        self.buf = ""
        self.send(f"{{ {command} ; }} 2>&1; echo \"@\"\"@{self.counter}@@:$?\"\n")
        out = self.read_until(re.escape(tag) + r":(\d+)", timeout)
        status = int(out.rsplit(":", 1)[1])
        body = out[: out.rfind(tag)]
        body = re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]|\x1b\][^\x07]*\x07|\r", "", body)
        return status, body.strip("\n")


class Qmp:
    def __init__(self, path):
        self.sock = socket.socket(socket.AF_UNIX)
        self.sock.connect(path)
        self.file = self.sock.makefile("r")
        self.file.readline()
        self.cmd("qmp_capabilities")

    def cmd(self, name, **arguments):
        self.sock.sendall((json.dumps({"execute": name, "arguments": arguments}) + "\n").encode())
        while True:
            reply = json.loads(self.file.readline())
            if "return" in reply or "error" in reply:
                return reply

    def screenshot(self, path):
        self.cmd("screendump", filename=os.path.abspath(path), format="png")

    def pixels(self, scratch):
        """What is on the screen now, three bytes for each dot."""
        self.cmd("screendump", filename=os.path.abspath(scratch), format="ppm")
        with open(scratch, "rb") as f:
            data = f.read()
        os.unlink(scratch)
        return data.split(b"\n", 3)[3]

    def drawn(self, path):
        """The part of the screen that is not black, from 0 to 1."""
        self.cmd("screendump", filename=os.path.abspath(path))
        with open(path, "rb") as f:
            pixels = f.read()[20:]
        os.unlink(path)
        sample = pixels[::97]
        return sum(value > 8 for value in sample) / max(1, len(sample))

    def keys(self, *names):
        self.cmd("send-key", keys=[{"type": "qcode", "data": n} for n in names])


def check_tuning(sh, check, profile):
    """The low-latency settings, the ASIO driver and DAW mode (modules/performance.nix)."""
    _, out = sh("cat /proc/cmdline")
    wanted = {"threadirqs", "rcu_nocbs=all"}
    if profile["kernel"] != "realtime":  # that one always preempts and gets no such setting
        wanted.add("preempt=full")
    check("low-latency boot settings", wanted <= set(out.split()), out.strip())

    _, out = sh("sysctl -n vm.swappiness vm.compaction_proactiveness | tr '\\n' ' '")
    check("memory settings", out.split()[-2:] == ["10", "0"], out.strip())

    tuning = profile["tuning"]
    maximum = tuning["power"] == "maximum"
    if maximum:
        _, out = sh("cat /proc/cmdline")
        wanted = ("intel_idle.max_cstate=1", "processor.max_cstate=1", "usbcore.autosuspend=-1", "pcie_aspm.policy=performance")
        check("maximum performance boot settings", all(w in out.split() for w in wanted), out.strip())
        _, out = sh("cat /sys/module/usbcore/parameters/autosuspend; cat /sys/module/snd_hda_intel/parameters/power_save")
        check("USB and sound cards never sleep", out.split()[-2:] == ["-1", "0"], " ".join(out.split()))
        status, _ = sh("systemctl is-active power-profiles-daemon")
        check("nothing sets the processor back to balanced", status != 0)

    if not maximum and not tuning["dawMode"]:
        status, _ = sh("systemctl is-active nixdaw-dawmode")
        check("DAW mode is left out, as the profile says", status != 0)
        return
    idle = "nixdaw-dawmode status | tr -d ' \\n'"
    status, out = sh(f"systemctl is-active nixdaw-dawmode; {idle}", 120)
    if maximum:
        # The service is on from the start. Switch it off, to see that it can put things back.
        check("sound comes first from the start", status == 0 and '"active":true' in out, " ".join(out.split()))
        sh("nixdaw-dawmode off", 60)
        sh(f"for i in $(seq 1 30); do {idle} | grep -q '\"active\":false' && break; sleep 2; done", 150)
    else:
        check("DAW mode service runs and waits", status == 0 and '"active":false' in out, " ".join(out.split()))

    # What the settings look like now, to compare after DAW mode.
    threads = "ps -eLo rtprio=,comm= | grep -E 'irq/[0-9]+-.*(snd|xhci|ehci)'"
    latency = "sudo od -An -td4 /dev/cpu_dma_latency"

    def priorities():
        return [line.split()[0] for line in sh(threads)[1].splitlines() if "irq/" in line]

    def wait_for(active, mode="[a-z]*"):
        # The service looks every two seconds, so an answer can still be the one from before.
        sh(f"for i in $(seq 1 30); do {idle} | grep -q '\"active\":{active},\"mode\":\"{mode}\"' && break; sleep 2; done", 150)
        return sh(idle)[1]

    rest = "off" if maximum else "auto"  # the setting in which nothing is tuned
    before = priorities()
    check("sound interrupt threads exist", bool(before) and "90" not in before, " ".join(before))

    if maximum:
        sh("nixdaw-dawmode auto", 60)
    # A program called "reaper" stands in for REAPER.
    # The copy is read-only, so a second run on the same machine has to remove it first.
    sh("rm -f /tmp/reaper; cp $(readlink -f $(command -v bash)) /tmp/reaper && systemd-run --user --collect --unit=fake-reaper /tmp/reaper -c 'sleep 900; true'", 120)
    sh(f"for i in $(seq 1 30); do {idle} | grep -q REAPER && break; sleep 2; done", 150)
    out = wait_for("true")
    check("a program called reaper is recognised", '"active":true' in out and '"REAPER"' in out, out.strip())
    now = priorities()
    check("sound interrupts run at priority 90", bool(now) and set(now) == {"90"}, " ".join(now))
    _, out = sh(latency)
    check("deep sleep is held off", out.split()[-1:] == ["10"], out.strip())

    sh(f"systemctl --user stop fake-reaper; nixdaw-dawmode {rest}", 120)
    out = wait_for("false")
    check("DAW mode switches off", '"active":false' in out, out.strip())
    check("interrupt priorities are put back", priorities() == before, " ".join(priorities()))
    _, out = sh(latency)
    check("sleep limit is released", out.split()[-1:] != ["10"], out.strip())

    # By hand, as the desktop user.
    status, _ = sh("nixdaw-dawmode on", 60)
    out = wait_for("true", "on")
    check("DAW mode can be switched on by hand", status == 0 and '"mode":"on"' in out and '"active":true' in out, out.strip())
    status, _ = sh("nixdaw-dawmode auto", 60)
    out = wait_for("true" if maximum else "false", "auto")
    check("and back to automatic", status == 0 and '"mode":"auto"' in out and f'"active":{"true" if maximum else "false"}' in out, out.strip())

    # The ASIO test program stands in for FL Studio, under its file name, through Wine.
    status, _ = sh("test -e /etc/nixdaw-test/asio-probe.exe")
    if status != 0 or not profile["windows"]["enable"] or not profile["windows"]["asio"]:
        return
    # The first Wine program creates the Wine folder, which takes minutes without KVM.
    # Do that first, so the waits below are only for the test program.
    sh("WINEDEBUG=-all WINEDLLOVERRIDES=mscoree,mshtml= nixdaw-wine --version", 900)
    status, _ = sh("test -e ~/.wine/.nixdaw-wineasio")
    check("WineASIO is registered in the Wine folder", status == 0)

    sh("rm -f /tmp/probe.log; cp /etc/nixdaw-test/asio-probe.exe /tmp/FL64.exe && chmod 755 /tmp/FL64.exe && systemd-run --user --collect --unit=fake-fl "
       "--property=StandardOutput=file:/tmp/probe.log --setenv=WINEDEBUG=-all --setenv=WINEDLLOVERRIDES=mscoree,mshtml= "
       "/run/current-system/sw/bin/nixdaw-wine /tmp/FL64.exe 90", 120)
    status, out = sh("for i in $(seq 1 100); do grep -q 'probe: ' /tmp/probe.log 2>/dev/null && break; sleep 3; done; cat /tmp/probe.log", 400)
    check("WineASIO opens and starts", "probe: running" in out, " ".join(out.split())[-200:])
    sh(f"for i in $(seq 1 30); do {idle} | grep -q FLStudio && break; sleep 2; done", 150)
    out = wait_for("true")
    check("a Windows DAW under Wine is detected", '"FLStudio"' in out, out.strip())
    # Only the program's own threads: PipeWire's are realtime anyway.
    _, out = sh("for p in $(pgrep -f 'FL64[.]exe'); do ps -Lo cls=,rtprio=,ni=,comm= -p $p; done")
    realtime = [line.strip() for line in out.splitlines() if line.split()[:1] == ["FF"]]
    check("the ASIO audio thread is realtime", bool(realtime), "; ".join(realtime))
    status, out = sh("for i in $(seq 1 100); do grep -q 'callbacks in' /tmp/probe.log && break; sleep 3; done; cat /tmp/probe.log", 400)
    found = re.search(r"probe: (\d+) callbacks", out)
    check("audio callbacks arrive", bool(found) and int(found.group(1)) > 0, " ".join(out.split())[-120:])
    if not maximum:
        wait_for("false")

    _, out = sh("nixdaw-latency-check --seconds 5 2>&1 || true; sudo nixdaw-latency-check --seconds 5 2>&1", 200)
    check("the latency check times wake-ups", bool(re.search(r"core +0: average +\d+ us", out)), " ".join(out.split())[-300:])


# Start something the way the desktop does. The launchers of GNOME (gio, xdg-open) start the program as
# their own child and leave. Without ExitType systemd then ends the service, and the new program with it.
LAUNCH = "systemd-run --user --collect --property=ExitType=cgroup"


def check_latency_checker(sh, check, qmp, out_dir, slow, desktop):
    """DPC counts per thread, the audio buffer and the menu entry (pkgs/nixdaw-tuning)."""
    # Something must be playing, so that there is a stream and a buffer to report.
    sh("systemd-run --user --collect --unit=fake-play pw-cat --playback --raw --format s16 --rate 48000 --channels 2 /dev/zero", 60)
    time.sleep(5 * slow)
    _, out = sh("sudo nixdaw-latency-check --seconds 5 --json - 2>/dev/null > /tmp/latency.json; cat /tmp/latency.json", 200)
    try:
        data = json.loads(out[out.index("{"):])
    except ValueError:
        check("the latency checker gives its figures", False, out[-300:])
        return
    counted = data["dpc"]
    top, driver = counted.get("top"), (counted.get("sources") or [{}])[0]
    check("DPCs are counted and none are lost", counted.get("total", 0) > 0 and counted.get("lost") == 0,
          f"total {counted.get('total')}, lost {counted.get('lost')}, error {counted.get('error')}")
    check("the thread with the most DPCs is named", bool(top) and top["count"] > 0,
          f"{top['process']} / {top['thread']}, {top['count']}" if top else "none")
    check("DPCs are traced to what queued them", bool(driver.get("name")),
          "; ".join(f"{r['name']} {r['count']}" for r in counted.get("sources", [])[:6]))
    audio = data["audio"]
    check("PipeWire answers the checker under sudo", not audio["assumed"] and audio["xruns"] is not None,
          f"{audio['quantum']} frames at {audio['rate']} Hz, dropouts {audio['xruns']}")
    check("the playing sound card stream is seen", bool(audio["alsa"]), str(audio["alsa"])[:200])
    status, out = sh("sudo ls /sys/kernel/tracing/instances")
    check("no tracing buffer is left behind", status == 0 and "nixdaw" not in out, out.strip())

    # The menu entry, started the way the menu starts it.
    launch = "kioclient exec" if desktop == "plasma" else "gio launch"
    sh(f"rm -rf ~/latency-reports; {LAUNCH} {launch} "
       "/run/current-system/sw/share/applications/nixdaw-latency-checker.desktop", 60)
    status, out = sh("for i in $(seq 1 150); do ls ~/latency-reports/*.html 2>/dev/null && break; sleep 4; done; "
                     "ls ~/latency-reports/*.html", 700)
    check("the Latency Checker menu entry makes a report", status == 0, out.strip()[-80:])
    if status == 0:
        status, out = sh("cat ~/latency-reports/*.html")
        with open(os.path.join(out_dir, "latency-report.html"), "w") as f:
            f.write(out)
        sh("for i in $(seq 1 60); do pgrep -f 'bin/.*firefox' >/dev/null && break; sleep 3; done", 300)
        time.sleep(40 * slow)
        qmp.screenshot(os.path.join(out_dir, "latency-report.png"))
    sh("systemctl --user stop fake-play; pkill -f firefox; pkill -f nixdaw-latency-report; true", 60)


def check_latency_tray(sh, check, qmp, out_dir, slow, wanted):
    """The icon next to the clock (modules/tray.nix), using the same D-Bus calls the desktop makes."""
    status, _ = sh("test -e /etc/xdg/autostart/nixdaw-latency-tray.desktop")
    if not wanted:
        check("the tray icon is left out, as the profile says", status != 0)
        return
    status, _ = sh("for i in $(seq 1 30); do pgrep -f nixdaw-latency-tray >/dev/null && break; sleep 2; done; "
                   "pgrep -f nixdaw-latency-tray", 100)
    check("the tray icon starts with the desktop", status == 0)

    # The icon waits for the desktop's tray, which comes late on a slow computer.
    sh("for i in $(seq 1 60); do busctl --user get-property org.kde.StatusNotifierWatcher /StatusNotifierWatcher "
       "org.kde.StatusNotifierWatcher RegisteredStatusNotifierItems | grep -q '\"' && break; sleep 2; done", 150)
    # Find the icon among the ones the tray knows about.
    _, out = sh(
        "for item in $(busctl --user get-property org.kde.StatusNotifierWatcher /StatusNotifierWatcher "
        "org.kde.StatusNotifierWatcher RegisteredStatusNotifierItems | cut -d' ' -f3- | tr -d '\"'); do "
        "case $item in */*) n=${item%%/*}; p=/${item#*/};; *) n=$item; p=/StatusNotifierItem;; esac; "
        "id=$(busctl --user get-property $n $p org.kde.StatusNotifierItem Id); echo \"SEEN $id\"; "
        "case $id in *nixdaw-latency*) echo \"ITEM $n $p $(busctl --user get-property $n $p org.kde.StatusNotifierItem Menu)\";; esac; done", 120)
    found = re.search(r'ITEM (\S+) (\S+) o "([^"]+)"', out)
    check("the system tray holds the icon", bool(found), found.group(0) if found else " ".join(out.split())[-300:])
    if not found:
        return
    name, _path, menu = found.groups()
    call = f"busctl --user call {name} {menu} com.canonical.dbusmenu"

    sh(f"{call} AboutToShow i 0", 60)  # what opening the menu does
    time.sleep(3 * slow)
    _, layout = sh(f"{call} GetLayout iias 0 1 0", 60)
    entries = re.findall(r'\(ia\{sv\}av\) (\d+) (?:(?!\(ia\{sv\}av\)).)*?"label" s "([^"]*)"', layout, re.S)
    labels = [label for _, label in entries]
    check("the tray menu shows the interrupt rates",
          any(re.fullmatch(r"Softirqs: \d+ per second, interrupts \d+ per second", label) for label in labels), " | ".join(labels))
    check("the tray menu shows the last check",
          any(label.startswith("Last check: ") and "none yet" not in label for label in labels), " | ".join(labels))

    ids = {label: number for number, label in entries}
    if "Check latency now" not in ids:
        check("the tray menu can start a check", False, " | ".join(labels))
        return
    count = "ls ~/latency-reports/*.html 2>/dev/null | wc -l"
    before = int(sh(count)[1].split()[-1])
    sh(f'{call} Event isvu {ids["Check latency now"]} clicked s "" 0', 60)
    _, out = sh(f"for i in $(seq 1 150); do [ $({count}) -gt {before} ] && break; sleep 4; done; {count}", 700)
    check("Check latency now in the tray makes a new report", int(out.split()[-1]) > before, f"{before} before, {out.split()[-1]} after")
    time.sleep(10 * slow)
    sh("pkill -f firefox; pkill -f nixdaw-latency-report; true", 60)
    time.sleep(10 * slow)
    qmp.screenshot(os.path.join(out_dir, "tray.png"))


def check_branding(sh, check, brand, desktop):
    """The name and pictures from profile.json (modules/branding.nix)."""
    _, out = sh('. /etc/os-release; echo "$NAME|$ID|$LOGO"; hostname')
    check("the system carries the brand name", out.startswith(f"{brand['name']}|{brand['fileName'].lower()}|daw-os-logo"), " ".join(out.split()))
    status, _ = sh(f"test -e /dev/disk/by-label/{brand['volumeId']}")
    check("the disc has the chosen label", status == 0, brand["volumeId"])
    title = f"{brand['menuPrefix']} {brand['name']} {brand['version']} {brand['menuLabel']}".strip()
    status, _ = sh(f"grep -qF '{title}' /iso/EFI/BOOT/grub.cfg && grep -qF 'text = \"{brand['name']}\"' /iso/EFI/BOOT/grub-theme/theme.txt")
    check("the boot menu shows the brand", status == 0, title)
    status, _ = sh("sw=/run/current-system/sw/share; test -s $sw/wallpapers/daw-os.png -a -s $sw/icons/hicolor/256x256/apps/daw-os-logo.png -a -s /etc/plymouth/logo.png")
    check("wallpaper, Start icon and splash logo are installed", status == 0)
    if desktop == "plasma":  # GNOME's About page reads os-release, and XFCE's is about XFCE only
        status, _ = sh(f"grep -qxF 'Name={brand['name']}' /etc/xdg/kcm-about-distrorc")
        check("the About page is branded", status == 0)


FOLDERS = rules.FOLDERS  # fileManager: its .desktop entry


def changed(before, after):
    """The part of the screen that is not the same any more, from 0 to 1."""
    dots = range(0, min(len(before), len(after)) - 2, 3 * 101)
    return sum(before[i:i + 3] != after[i:i + 3] for i in dots) / max(1, len(dots))


def opened(process):
    """A command that finds a program that is open. Thunar always runs, so there only a window counts."""
    if process == "thunar":
        return ("for w in $(DISPLAY=:0 xprop -root _NET_CLIENT_LIST | grep -o '0x[0-9a-f]*'); do DISPLAY=:0 xprop -id $w WM_CLASS 2>/dev/null; done"
                " | grep -i thunar")
    return f"pgrep -af {process} | grep -v -e file-manager-service -e 'dolphin --daemon'"


def check_file_manager(sh, check, qmp, out_dir, slow, name):
    """The chosen program opens folders for other programs, shows a window, and leaves when it closes."""
    scratch = os.path.join(out_dir, "screen.ppm")
    # "Show in folder" is answered by a process without a window, in all of them. It is not an open file manager.
    running = opened(name)
    sh("mkdir -p ~/Music/Takes && echo take > ~/Music/Takes/take-1.wav")
    bus = "org.freedesktop.FileManager1 /org/freedesktop/FileManager1 org.freedesktop.FileManager1"
    for shot, what, command in (
        ("open-folder", "opening a folder", f"{LAUNCH} --unit=open-folder /run/current-system/sw/bin/xdg-open $HOME/Music"),
        ("show-in-folder", "Show in folder", f"busctl --user call {bus} ShowItems ass 1 file://$HOME/Music/Takes/take-1.wav ''"),
    ):
        check(f"{name} is closed before {what}", sh(running)[0] != 0)
        time.sleep(3 * slow)
        bare = qmp.pixels(scratch)
        sh(command, 90)
        status, out = sh(f"for i in $(seq 1 30); do {running} >/dev/null && break; sleep 2; done; {running}", 100)
        check(f"{what} starts {name}", status == 0, out.strip()[:200])
        end = time.time() + 90 * slow
        while (part := changed(bare, qmp.pixels(scratch))) < 0.2 and time.time() < end:
            qmp.keys("shift")  # a screen that locks itself while we wait would hide the window
            time.sleep(2)
        check(f"{what} shows a window", part >= 0.2, f"{part:.0%} of the screen changed")
        time.sleep(5 * slow)
        qmp.screenshot(os.path.join(out_dir, f"{shot}.png"))
        qmp.keys("alt", "f4")
        status, out = sh(f"for i in $(seq 1 15); do {running} >/dev/null || break; sleep 1; done; {running}", 60)
        check(f"nothing of {name} runs after its window closes", status != 0, out.strip()[:200])
        if name != "thunar":
            sh(f"pkill -f {name}; true")


def check_desktop(sh, check, qmp, out_dir, slow, profile):
    """The About page and the Windows-style shortcuts."""
    program, about, monitor, settings, snip = {
        "gnome": ("gnome-control-center system about", "[g]nome-control-center", "gnome-system-monitor", "gnome-control-center", None),  # a part of GNOME Shell itself
        "plasma": ("kcmshell6 kcm_about-distro", "[k]cm_about-distro", "plasma-systemmonitor", "systemsettings", "spectacle"),
        "xfce": ("xfce4-about", "[x]fce4-about", "xfce4-taskmanager", "xfce4-settings-manager", "xfce4-screenshooter"),
    }[profile["desktop"]]
    sh(f"systemd-run --user --collect --unit=about /run/current-system/sw/bin/{program}", 60)
    status, _ = sh(f"for i in $(seq 1 30); do pgrep -f '{about}' >/dev/null && break; sleep 2; done; pgrep -f '{about}'", 100)
    check("the About page opens", status == 0)
    time.sleep(25 * slow)
    qmp.screenshot(os.path.join(out_dir, "about.png"))
    sh("systemctl --user stop about; true", 60)

    # Windows-style shortcuts, pressed on the virtual keyboard.
    for shot, keys, process in (
        ("shortcut-explorer", ("meta_l", "e"), profile["fileManager"]),
        ("shortcut-taskmanager", ("ctrl", "shift", "esc"), monitor),
        ("shortcut-settings", ("meta_l", "i"), settings),
        ("shortcut-snip", ("meta_l", "shift", "s"), snip),
    ):
        if not process:
            qmp.keys(*keys)
            time.sleep(10 * slow)
            qmp.screenshot(os.path.join(out_dir, f"{shot}.png"))
            qmp.keys("esc")
            continue
        # A program that is already running would make this check pass without the shortcut.
        check(f"{process} is closed before its shortcut", sh(opened(process))[0] != 0)
        qmp.keys(*keys)
        status, _ = sh(f"for i in $(seq 1 30); do {opened(process)} >/dev/null && break; sleep 2; done; {opened(process)}", 100)
        check(f"shortcut {'+'.join(keys)} opens {process}", status == 0)
        time.sleep(10 * slow)
        qmp.screenshot(os.path.join(out_dir, f"{shot}.png"))
        if process == "thunar":
            qmp.keys("alt", "f4")
            time.sleep(2 * slow)
        else:
            sh(f"pkill -f {process}; true")

    check_file_manager(sh, check, qmp, out_dir, slow, profile["fileManager"])

    time.sleep(3 * slow)
    qmp.keys("meta_l")
    time.sleep(10 * slow)
    qmp.screenshot(os.path.join(out_dir, "start-menu.png"))
    qmp.keys("esc")


def check_programs(sh, check, profile):
    """Settings that decide which programs and settings are on the image."""
    desktop = profile["desktop"]
    status, out = sh("ss -Hltn | grep -vE '127[.]0[.]0[.]|\\[::1\\]'; systemctl is-active sshd")
    check("no SSH server, nothing listens for the network", "active" not in out.split() and ":22 " not in out, " ".join(out.split())[:200])
    _, out = sh("ffmpeg -hide_banner -encoders 2>/dev/null | grep -oE 'libmp3lame|libx264 |libopus|flac ' | sort -u | tr '\\n' ' '", 120)
    check("FFmpeg has the usual codecs", all(c in out for c in ("libmp3lame", "libopus", "flac")), out.strip())
    locale = profile["locale"]
    layout = locale["keyboard"].split(":")[0]
    command, wanted = {
        "gnome": ("gsettings get org.gnome.desktop.input-sources sources", f"('xkb', '{layout}"),
        "plasma": ("cat /etc/xdg/kxkbrc", f"LayoutList={layout}"),
        "xfce": ("DISPLAY=:0 xprop -root _XKB_RULES_NAMES", f'"{layout}"'),
    }[desktop]
    _, out = sh("readlink /etc/localtime; . /etc/locale.conf; echo $LANG; " + command)
    check("time zone, language and keyboard", locale["timeZone"] in out and f"{locale['language']}.UTF-8" in out
          and wanted in out, " ".join(out.split()))
    _, out = sh("xdg-mime query default inode/directory")
    check(f"folders open in {profile['fileManager']}", FOLDERS[profile["fileManager"]] + ".desktop" in out.split(), out.strip())
    own = FOLDERS[{"gnome": "nautilus", "plasma": "dolphin", "xfce": "thunar"}[desktop]]
    status, _ = sh(f"test -e /run/current-system/sw/share/applications/{own}.desktop")
    check("the desktop's own file manager is installed too", status == 0, own)
    if desktop == "xfce":  # 0 stands for never, any other number is a time in minutes
        _, out = sh("for key in ac battery; do xfconf-query -c xfce4-power-manager -p /xfce4-power-manager/inactivity-on-$key; done")
        check("the computer never goes to sleep by itself", out.split() == ["0", "0"], " ".join(out.split()))
        # Thunar always runs here, and must not answer for another file manager
        _, out = sh("busctl --user call org.freedesktop.DBus /org/freedesktop/DBus org.freedesktop.DBus StartServiceByName su org.freedesktop.FileManager1 0;"
                    " busctl --user status org.freedesktop.FileManager1 | grep ^CommandLine=")
        check(f"Show in folder goes to {profile['fileManager']}", profile["fileManager"] in out.lower().split("/")[-1], out.strip()[-120:])
    status, _ = sh("test -e /etc/nixdaw/inputs/rustyfiles/nix/package.nix")
    check("the source of RustyFiles is on the image only when it is used", (status == 0) == (profile["fileManager"] == "rustyfiles"))
    if profile["fileManager"] == "rustyfiles":
        status, out = sh("cd /run/current-system/sw/share/thumbnailers && ls pdf.thumbnailer ffmpegthumbnailer.thumbnailer && systemctl --user cat gvfs-daemon.service")
        check("network shares and pictures of videos and PDF files are set up", status == 0, " ".join(out.split())[-200:])
    if desktop == "gnome":
        _, out = sh("gsettings get org.gnome.shell favorite-apps")
        wanted = ", ".join(f"'{name}.desktop'" for name in profile["taskbar"]["pinned"])
    elif desktop == "xfce":
        # The taskbar makes a file of its own as soon as something changes.
        _, out = sh("cat ~/.config/xfce4/panel/docklike-*.rc 2>/dev/null || cat /etc/xdg/xfce4/panel/docklike.rc")
        wanted = "pinned=" + "".join(f"{name};" for name in profile["taskbar"]["pinned"])
    else:
        _, out = sh("cat ~/.config/plasma-org.kde.plasma.desktop-appletsrc")
        wanted = ",".join(f"applications:{name}.desktop" for name in profile["taskbar"]["pinned"])
    check("the chosen programs are pinned to the taskbar", wanted in out, wanted)
    for app in profile["apps"]:
        entry = "/run/current-system/sw/share/applications/nixdaw-" + app["file"].replace(".", "-") + ".desktop"
        status, _ = sh(f"grep -qxF 'Name={app['name']}' {entry} && test -s /etc/nixdaw/apps/{app['file']}")
        check(f"{app['name']} is in the Start menu", status == 0, app["file"])
    if profile["windows"]["enable"]:
        _, out = sh("nixdaw-plugins list")
        try:
            there = [os.path.basename(e["path"]) for e in json.loads(out.strip().splitlines()[-1])["installers"]]
        except (ValueError, IndexError):
            there = None
        status, _ = sh("(for f in /etc/nixdaw/plugins/*; do [ ! -L \"$f\" ] || test -s \"$f\" || exit 1; done)")
        check("the plug-in installers are on the image", there == [p["file"] for p in profile["plugins"]] and status == 0,
              f"{len(there or [])} of {len(profile['plugins'])}")


def check_sound(sh, check, profile):
    """The settings for one sound card and the extra parts, as the running sound server reports them."""
    audio, card = profile["audio"], profile["soundCard"]
    if audio["systemCheck"]:
        status, out = sh("test -w /dev/cpu_dma_latency && rtcqs", 120)
        check("the system check for sound runs", status == 0 and "Power management can be controlled" in " ".join(out.split()),
              f"{out.count('OK')} OK, {out.count('WARNING')} warnings")
    if card["implicitFeedback"]:
        _, out = sh("sudo modprobe snd_usb_audio; cat /sys/module/snd_usb_audio/parameters/implicit_fb")
        check("USB sound cards take the clock from their inputs", out.strip().startswith("Y"), out.strip()[:40])
    if audio["server"] == "jack2":
        _, out = sh("systemctl show -P ExecStart jack | grep -oE -- '-n[0-9]+'")
        check("JACK has the chosen number of buffers", f"-n{audio['jackPeriods']}" in out, out.strip())
        if audio["jackDesktopSound"]:
            # Plays through ALSA's standard output, and looks whether that reaches JACK.
            status, out = sh("for i in $(seq 30); do jack_lsp -c system:playback_1 | grep cloop && break; sleep 1; done; jack_lsp -c system:playback_1 | grep -q cloop && timeout 20 aplay -q -d 2 -f cd /dev/zero", 120)
            check("other programs have sound next to JACK", status == 0, " ".join(out.split())[-200:] or sh("systemctl status --no-pager -n 8 jack-session")[1][-400:])
        return

    # Everything the sound server knows, one property on each line.
    def known(kind, name, wanted, seconds=20):
        """The properties of the first thing whose name fits."""
        command = (f"for i in $(seq {seconds}); do id=$(pw-cli ls {kind} 2>/dev/null | tr -d '\\t\"' | awk '/^id /{{i=$2+0}} /^ *{wanted} = {name}/{{print i; exit}}');"
                   " [ -z \"$id\" ] || break; sleep 1; done; [ -n \"$id\" ] && pw-cli info $id | tr -d '\"'")
        return sh(command, 60)[1]

    def holds(text, wanted):
        return all(re.search(rf"{re.escape(name)} = {re.escape(value)}\s", text) for name, value in wanted.items())

    part = re.escape(card["match"].removeprefix("alsa_card."))
    wanted = {name: str(value) for name, value in (
        ("api.alsa.headroom", card["headroom"]), ("api.alsa.period-size", card["periodSize"]), ("api.alsa.period-num", card["periods"]),
        ("audio.rate", card["rate"]), ("audio.format", card["format"])) if value}
    wanted.update({name: "true" for name, on in (("api.alsa.disable-tsched", card["irqMode"]), ("api.alsa.disable-batch", card["disableBatch"])) if on})
    if card["neverSleep"]:
        wanted["session.suspend-timeout-seconds"] = "0"
    if wanted:
        out = known("Node", f"alsa_output[.].*{part}", "node.name")
        check("the sound card has the chosen settings", holds(out, wanted), str(wanted) if holds(out, wanted) else " ".join(out.split())[-400:])
    if card["proAudio"]:
        out = known("Node", f"alsa_output[.].*{part}.*pro-output", "node.name")
        check("the sound card shows all its outputs as they are", "device.profile.pro = true" in out or "pro-output" in out, " ".join(re.findall(r"node.name = \S+", out)))
    if card["name"]:
        out = known("Device", f"alsa_card[.].*{part}", "device.name")
        check("the sound card has the chosen name", holds(out, {"device.description": card["name"]}), " ".join(re.findall(r"device.description = .*", out)))
    for part, name in (("noiseRemoval", "daw_os_noise_removal"), ("virtualCable", "daw_os_cable_input"), ("network", "daw_os_network")):
        if part in audio["modules"]:
            out = known("Node", f"{name}$", "node.name")
            check(f"the sound server has {part}", name in out, " ".join(re.findall(r"(?:media.class|node.description) = .*", out)))
    if "equalizer" in audio["modules"]:
        check("the equaliser is installed", sh("command -v easyeffects")[0] == 0)
    if audio["allowedRates"] != rules.DEFAULTS["audio"]["allowedRates"]:
        _, out = sh("pw-metadata -n settings 0 | grep allowed-rates")
        check("the card may switch to the chosen rates", re.findall(r"\d{5,6}", out.split("value:")[-1]) == [str(rate) for rate in audio["allowedRates"]], out.strip()[:200])
    if audio["resampleQuality"] != 4:
        _, out = sh("(timeout 8 pw-cat -p --raw --rate 44100 /dev/zero >/dev/null 2>&1 &); sleep 3; pw-dump | grep '\"resample.quality\":' | sort -u")
        check("sample rates are converted with the chosen quality", re.search(rf":\s*\"?{audio['resampleQuality']}\b", out) is not None, out.strip())
    if audio["jackByDefault"]:
        _, out = sh("grep -h ^Exec= /run/current-system/sw/share/applications/*rdour*.desktop")
        if "ardour" in audio["daws"]:
            check("music programs start with JACK", "/pw-jack " in out, out.strip()[:200])


def check_more(sh, check, qmp, out_dir, slow, profile):
    """Choices about the desktop, language, browser, network and Wine. Only what differs from the standard."""
    gnome, xfce = profile["desktop"] == "gnome", profile["desktop"] == "xfce"
    standard = rules.DEFAULTS

    def holds(name, command, *wanted, seconds=60):
        _, out = sh(command, seconds)
        check(name, all(w in out for w in wanted), " ".join(out.split())[-300:])

    def kwin(group, key):
        return f"echo \"<$(kreadconfig6 --file kwinrc --group {group} --key {key})>\""

    desk, locale, windows = profile["desktopSettings"], profile["locale"], profile["windows"]
    if desk["nightLight"] and xfce:
        holds("night light is on", "echo $(systemctl --user is-active daw-os-night-light) $(systemctl --user show -P NRestarts daw-os-night-light)", "active 0")
    elif desk["nightLight"]:
        holds("night light is on", "dconf read /org/gnome/settings-daemon/plugins/color/night-light-enabled" if gnome else kwin("NightColor", "Active"), "true")
    if desk["windowButtons"] != "standard":
        left = desk["windowButtons"] == "left"
        if gnome:
            holds("the window buttons are as chosen", "gsettings get org.gnome.desktop.wm.preferences button-layout", "'close,minimize,maximize:'" if left else "':close'")
        elif xfce:
            holds("the window buttons are as chosen", "echo \"<$(xfconf-query -c xfwm4 -p /general/button_layout)>\"", "<CHM|>" if left else "<|C>")
        else:
            holds("the window buttons are as chosen", kwin("org.kde.kdecoration2", "ButtonsOnLeft" if left else "ButtonsOnRight"), "<XIA>" if left else "<X>")
    if desk["screenScale"] and gnome:
        holds("the size of the screen is as chosen", "gdbus call --session --dest org.gnome.Mutter.DisplayConfig --object-path /org/gnome/Mutter/DisplayConfig "
              "--method org.gnome.Mutter.DisplayConfig.GetCurrentState | grep -oE \"\\(0, 0, [0-9.]+, uint32\"", f"0, 0, {desk['screenScale'] / 100},")
    if desk["screenScale"] and xfce:
        holds("the size of the screen is as chosen", "echo \"<$(xfconf-query -c xsettings -p /Gdk/WindowScalingFactor)>\"", f"<{desk['screenScale'] // 100}>")
    removed = [name for name in profile["desktopRemove"] if name in rules.DESKTOP_PROGRAMS[profile["desktop"]]]
    if removed:
        programs = " ".join({"decibels": "org.gnome.Decibels", "gnome-disk-utility": "gnome-disks"}.get(name, name) for name in removed)
        _, out = sh(f"for p in {programs}; do command -v $p; done")
        check("the programs to leave out are not there", "/" not in out, out.strip() or programs)
    kinds = {"audio": ("audio/x-wav", "audio/flac", "audio/mpeg"), "midi": ("audio/midi",), "video": ("video/mp4",), "web": ("x-scheme-handler/https",)}
    for kind, name in profile["defaultApps"].items():
        if name:
            _, out = sh("; ".join(f"xdg-mime query default {mime}" for mime in kinds[kind]))
            check(f"{kind} files open in {name}", out.split() == [f"{name}.desktop"] * len(kinds[kind]), " ".join(out.split()))
    for name, font in (("cjk", "Noto Sans CJK"), ("world", "Noto Sans Arabic")):
        if name in profile["fonts"]["extra"]:
            holds(f"fonts for more scripts: {name}", f"fc-list | grep -m1 '{font}'", font)
    if profile["browser"] != standard["browser"]:
        holds("Firefox has the chosen settings", "command -v firefox; cat /etc/firefox/policies/policies.json", "firefox", *profile["browser"]["languages"],
              *([profile["browser"]["homepage"]] if profile["browser"]["homepage"] else []), *(["DisableTelemetry"] if profile["browser"]["noTelemetry"] else []))
    if locale["more"]:
        holds("more languages to choose", "locale -a", *(f"{language}.utf8" for language in locale["more"]))
    if locale["keyboardOptions"]:
        holds("the special keys are set", "gsettings get org.gnome.desktop.input-sources xkb-options" if gnome else "DISPLAY=:0 xprop -root _XKB_RULES_NAMES" if xfce else "cat /etc/xdg/kxkbrc", *locale["keyboardOptions"])
    if locale["inputMethod"]:
        engines = {"chinese": "libpinyin", "japanese": "mozc-on", "korean": "hangul"} if gnome else {"chinese": "pinyin", "japanese": "mozc", "korean": "hangul"}
        if gnome:
            holds("the input methods are in the list of keyboards", "gsettings get org.gnome.desktop.input-sources sources", *(f"'{engines[language]}'" for language in locale["inputMethod"]))
        # IBus itself has to know them, or choosing one does nothing.
        command = "export WAYLAND_DISPLAY=wayland-0; for i in $(seq 30); do ibus list-engine 2>/dev/null | grep -qE 'pinyin|mozc|hangul' && break; sleep 2; done; ibus list-engine 2>&1 | grep -E 'IBus|pinyin|mozc|hangul'" \
            if gnome else "for i in $(seq 30); do pgrep fcitx5 >/dev/null && break; sleep 2; done; pgrep -a fcitx5; cat /etc/xdg/fcitx5/profile"
        holds("typing with an input method", command, *(engines[language] for language in locale["inputMethod"]), *([] if gnome else ["bin/fcitx5"]), seconds=200)
    if profile["extras"]["printing"]:
        holds("printing is ready", "systemctl is-active cups.socket; lpstat -r", "active", "scheduler is running")
    check_devices(sh, check, holds, profile)
    if profile["network"]["openPorts"]:
        _, out = sh("sudo iptables -S nixos-fw")
        wanted = [f"-p {kind} -m {kind} --dport {numbers.replace('-', ':')} " for kind, numbers in (item.split(":") for item in profile["network"]["openPorts"])]
        check("the chosen ports are open", all(w in out for w in wanted), "; ".join(wanted))
    if not windows["enable"]:
        return
    if windows["wine"] == "staging":
        holds("Wine is the newer one", "wine --version", "Staging")
    if windows["wine"] in ("ableton", "cubase"):
        holds("Wine is the one for that program", "readlink -f $(command -v wine)", {"ableton": "wine-d2d1-nspa", "cubase": "wine-cubase"}[windows["wine"]])
    if windows["manager"]:
        check(f"{windows['manager']} is installed", sh(f"command -v {windows['manager']}")[0] == 0)
    if not windows["asio"]:
        check("there is no ASIO driver", sh("command -v wineasio-settings")[0] != 0)
    if windows["scale"] != 100:
        # The very first program in a new Wine folder, and its real size: the registry alone says too little.
        run = "systemd-run --user --collect -q"
        sh(f"{run} --unit=scaled --setenv=WINEPREFIX=/home/nixos/scaled --setenv=WINEDEBUG=-all --setenv=WINEDLLOVERRIDES=mscoree,mshtml= /run/current-system/sw/bin/nixdaw-wine winecfg", 60)
        # Not by its title: GNOME's frame around the window has the same one.
        xprop = f"{run} --pipe --wait /run/current-system/sw/bin/xprop"
        size = (f"for w in $({xprop} -root _NET_CLIENT_LIST 2>/dev/null | grep -o '0x[0-9a-f]*'); do {xprop} -id $w WM_CLASS WM_NORMAL_HINTS 2>/dev/null; done"
                " | grep -A9 winecfg.exe | grep 'minimum size'")
        _, out = sh(f"for i in $(seq 100); do {size} && break; sleep 5; done", 200)
        width = re.search(r"minimum size: (\d+)", out)
        check(f"Windows programs are {windows['scale']} percent", width and abs(int(width[1]) / 406 - windows["scale"] / 100) < 0.1, out.strip())
        time.sleep(5 * slow)
        qmp.screenshot(os.path.join(out_dir, "windows-scale.png"))
        sh("systemctl --user stop scaled; WINEPREFIX=/home/nixos/scaled wineserver -k; sleep 3; rm -rf /home/nixos/scaled", 60)


def check_devices(sh, check, holds, profile):
    """Graphics, devices, drivers and power. An emulator has no such cards, so this looks at what is set up."""
    hardware, tuning = profile["hardware"], profile["tuning"]
    if not rules.nvidia(profile):
        # What Mesa draws with, not only whether it is there. The emulator has no card, so it is the processor.
        _, out = sh("for i in 64 32; do ls -d /run/opengl-driver$([ $i = 64 ] || echo -32)/lib/libvulkan_{radeon,intel,nouveau}.so /run/opengl-driver$([ $i = 64 ] || echo -32)/lib/dri/{radeonsi,iris,nouveau}_dri.so; done | wc -l")
        check("Mesa has the drivers for AMD, Intel and NVIDIA, also for 32-bit programs", out.split()[-1:] == ["12"], out.strip())
    if "opencl" in hardware["mesa"]:
        holds("programs may calculate through Mesa", "clinfo -l; echo \"kind: $RUSTICL_ENABLE\"", "rusticl", "Device #0", "radeonsi", seconds=120)
    if "tools" in hardware["mesa"]:
        holds("Mesa draws with OpenGL and Vulkan", "eglinfo -B 2>/dev/null | grep -m 3 'version string'; vulkaninfo --summary 2>/dev/null | grep -E 'driverName|driverInfo'; command -v nvtop", "Mesa", "driverName", "nvtop", seconds=120)
    if hardware["videoAcceleration"]:
        holds("the programs that let the graphics card play video are there", "ls /run/opengl-driver/lib/dri; command -v vainfo", "iHD_drv_video.so", "i965_drv_video.so", "radeonsi_drv_video.so", "vainfo")
    if not hardware["bluetooth"]:
        check("Bluetooth is off", sh("systemctl is-active bluetooth || lsmod | grep -w bluetooth")[0] != 0)
    if "streamdeck" in hardware["devices"]:
        holds("a Stream Deck may be used, and its program is there", "command -v streamdeck; grep -lrs 0fd9 /etc/udev/rules.d/", "streamdeck", "rules")
    if "tablet" in hardware["devices"]:
        check("the program for drawing tablets runs", sh("for i in $(seq 30); do systemctl --user -q is-active opentabletdriver && break; sleep 2; done; systemctl --user -q is-active opentabletdriver")[0] == 0)
    for name in hardware["extraDrivers"]:
        # modprobe -n loads nothing, and fails when the driver is not made for this kernel.
        module = {"r8125": "r8125", "rtl8189es": "8189es", "rtl8189fs": "8189fs", "rtl88x2bu": "88x2bu"}[name]
        status, out = sh(f"sudo modprobe -n {module} && modinfo -F vermagic {module}; uname -r")
        check(f"the driver {name} fits this kernel", status == 0 and len({line.split()[0] for line in out.splitlines() if line.strip()}) == 1, out.strip())
    if profile["kernelSettings"]["blockModules"]:
        blocked = [name.replace("-", "_") for name in profile["kernelSettings"]["blockModules"]]
        _, out = sh("lsmod | cut -d ' ' -f 1")
        check("the blocked drivers do not run", not set(blocked) & set(out.split()), ", ".join(blocked))
    if not tuning["smt"]:
        holds("each core has one thread", "cat /sys/devices/system/cpu/smt/control; cat /proc/cmdline", "nosmt")
    if tuning["laptop"]:
        holds("TLP saves power, and nothing else does", "systemctl is-active tlp power-profiles-daemon; busctl --system list | grep -o 'net.hadess.PowerProfiles.*tlp'; test -s /run/tlp/last_pwr && echo applied", "active", "inactive", "tlp-pd", "applied")
    if tuning["wifiAwake"]:
        holds("Wi-Fi does not save power", "NetworkManager --print-config", "wifi.powersave=2")
    if profile["memory"]["zram"]:
        holds("memory is compressed", "cat /proc/swaps", "/dev/zram0")
    if profile["storage"]["scheduler"] == "bfq":
        holds("hard disks get their own order of reading", "cat /etc/udev/rules.d/98-block-io-scheduler.rules; sudo modprobe -n bfq && echo ready", "bfq", "ready")


def check_choices(sh, check, profile):
    """Settings about starting, disk space and extra ways to get programs."""
    def has(command):
        return sh(command)[0] == 0
    _, out = sh("cat /proc/cmdline; systemctl show -P LoadState plymouth-start.service; cat /proc/sys/kernel/printk")
    boot = profile["boot"]
    check("start-up picture and messages", ("loaded" in out.split()) == boot["splash"] and (f"loglevel={7 if boot['messages'] else 4}" in out), " ".join(out.split())[-120:])
    check("manuals", has("test -e /run/current-system/sw/share/man/man1/ls.1.gz") == profile["iso"]["manuals"])
    _, out = sh("ls /iso/Files 2>/dev/null")
    check("your own files are on the stick", sorted(out.split()) == sorted(profile["iso"]["files"]), " ".join(out.split()))
    check("parts for virtual machines", has("systemctl cat vmtoolsd.service vmware.service 2>/dev/null | grep -q .") == profile["iso"]["vmTools"])
    check("the stick can keep files only when that is chosen", has("command -v daw-os-keep") == profile["live"]["persistence"])
    check("rescue tools", has("command -v gparted") == profile["iso"]["rescueTools"])
    chosen = profile["storage"]["filesystems"]
    found = {name: has(f"command -v {tool} || sudo sh -c 'command -v {tool}'") for name, tool in (("xfs", "mkfs.xfs"), ("ntfs", "mkfs.ntfs"), ("f2fs", "mkfs.f2fs"))}
    check("tools for the chosen file systems", all(found[name] for name in found if name in chosen), str(found))
    zfs = "zfs" in chosen and profile["kernel"] == "default"
    check("ZFS is there only when it is chosen", has("sudo modinfo zfs >/dev/null 2>&1") == zfs)
    extras = profile["extras"]
    check("Flatpak is there only when it is chosen", has("command -v flatpak") == extras["flatpak"])
    if extras["flatpak"]:
        status, out = sh("systemctl show -P ActiveState -P SubState daw-os-flathub; flatpak remotes --columns=name")
        check("Flathub is added, or waits for internet", status == 0 and ("flathub" in out or "activating" in out or "active" in out), " ".join(out.split()))
    check("AppImage files start only when that is chosen", has("test -e /proc/sys/fs/binfmt_misc/appimage || ls /proc/sys/fs/binfmt_misc | grep -qi appimage") == extras["appimage"])
    formats = profile["locale"]["formats"]
    if formats:
        _, out = sh("cat /etc/locale.conf; LC_ALL= LC_TIME=" + formats + ".UTF-8 locale -k LC_TIME 2>&1 | head -3")
        check("dates in the chosen format", f"LC_TIME={formats}.UTF-8" in out and "LC_NUMERIC" not in out, " ".join(out.split())[:200])
    if profile["branding"]["edition"]:
        _, out = sh("grep ^VARIANT= /etc/os-release")
        check("the edition is in the system information", profile["branding"]["edition"] in out, out.strip())


def check_gnome(sh, check, theme):
    """The themes and extensions that a new user gets (modules/gnome.nix and mac-style.nix)."""
    extensions = ["dash-to-dock@micxgx.gmail.com", "appindicatorsupport@rgcjonas.gmail.com"]
    style = theme["macStyle"]
    if style != "off":
        extensions += ["user-theme@gnome-shell-extensions.gcampax.github.com", "blur-my-shell@aunetx"]
    _, out = sh("gnome-extensions list --active")
    check("the GNOME extensions are active", all(e in out.split() for e in extensions), " ".join(out.split()))
    # The sign-in screen is a GNOME desktop too, and can stand in front of the user's own.
    _, out = sh("loginctl show-session $(loginctl show-seat seat0 -P ActiveSession) -p Name -p Class; id -un")
    check("the user's own desktop is in front", "Class=user" in out.split() and f"Name={out.split()[-1]}" in out.split(), " ".join(out.split()))
    if style == "off":
        return
    mode = theme["mode"].capitalize()
    name = {"whitesur": "WhiteSur", "tahoe": "MacTahoe"}[style] + f"-{mode}"
    _, out = sh("for k in gtk-theme icon-theme cursor-theme; do gsettings get org.gnome.desktop.interface $k; done; "
                "dconf read /org/gnome/shell/extensions/user-theme/name")
    wanted = [name, f"MacTahoe-{mode.lower()}", "MacTahoe-cursors", name]
    check("the MacOSStyle theme is on", re.findall(r"'([^']*)'", out) == wanted, " ".join(out.split()))
    share = "/run/current-system/sw/share"
    status, _ = sh(f"test -s {share}/themes/{name}/gnome-shell/gnome-shell.css -a -s {share}/themes/{name}/gtk-3.0/gtk.css "
                   f"-a -s {share}/icons/{wanted[1]}/index.theme -a -d {share}/icons/{wanted[2]}/cursors")
    check("its files are on the system", status == 0)
    status, _ = sh("css=$(sed -n 's|.*file://\\([^\"]*\\).*|\\1|p' ~/.config/gtk-4.0/gtk.css); test -s \"$css\"")
    check("GTK 4 programs have it too", status == 0)


def check_first_start(sh, check, qmp, out_dir, slow, profile):
    """What was marked in the ISO builder installs by itself at the first sign-in."""
    marked = [p for p in profile["plugins"] if p.get("firstStart")]
    if not marked and not profile["windows"]["parts"]:
        return
    folder = "~/.local/share/nixdaw"
    end = time.time() + 600 * slow + 600 * len(profile["windows"]["parts"])  # each part goes to two places
    busy, shown = False, 0
    while time.time() < end:
        _, out = sh(f"cat {folder}/first-start.log; ls {folder}")
        if not busy and "installing" in out:
            busy = True
            time.sleep(2)
            qmp.screenshot(os.path.join(out_dir, "first-start.png"))
        # Show each step when it happens, so that a stop is easy to place.
        steps = [line for line in out.splitlines() if not line.startswith("first-start.log") and re.search(r"(installing|installed|stopped|Windows folder)\b.*\.", line)]
        for line in steps[shown:]:
            print(f"  {time.strftime('%H:%M:%S')} {line}", flush=True)
        shown = max(shown, len(steps))
        if re.search(r"\d+ of \d+ installed\.", out):
            break
        time.sleep(5)
    time.sleep(3 * slow)
    qmp.screenshot(os.path.join(out_dir, "first-start-done.png"))
    print(out, flush=True)
    _, notes = sh(f"tr -d '\\n' < {folder}/plugins.json")
    try:
        known = json.loads(next(line for line in notes.splitlines() if line.startswith("{")))
    except (ValueError, StopIteration):
        known = {}
    bridge = profile["windows"]["vstBridge"]
    for item in marked:
        target = item.get("target", "linux")
        places = ["linux", "windows"] if target == "both" else [target]
        places = list(dict.fromkeys(p if bridge else "windows" for p in places))
        # An installer of an unknown kind has to be left alone, not run without anyone watching.
        ok = item["file"] != "odd.exe"
        found = {place: known.get(f"{place}:{item['file']}", {}).get("ok") for place in places}
        check(f"{item['name']} {'installed by itself' if ok else 'waits for the person'}", all(v is ok for v in found.values()), str(found))
    for part in profile["windows"]["parts"]:
        found = {key: value.get("ok") for key, value in known.items() if key.endswith(f":part:{part}")}
        check(f"the Windows part {part} is there", bool(found) and all(found.values()), str(found))
    status, _ = sh("nixdaw-plugins first-start", 120)
    check("a second sign-in installs nothing again", status == 0)


def check_smooth(sh, check, wanted):
    """Smooth and its source are there when profile.json chooses it, and nothing of it is there otherwise."""
    status, _ = sh("test -e /run/current-system/sw/bin/smooth || test -e /etc/nixdaw/inputs/smooth")
    check("Smooth is on the image only when it is chosen", (status == 0) == wanted)
    if wanted:
        status, out = sh("test -e /etc/nixdaw/inputs/smooth/flake.nix && smooth --check")
        check("Smooth understands its settings", status == 0 and "/etc/xdg/smooth/config.toml" in out, out.strip())


def check_twindesk(sh, check, qmp, out_dir, slow, wanted):
    """TwinDesk is there and starts when profile.json chooses it, and nothing of it is there otherwise."""
    status, _ = sh("test -e /run/current-system/sw/share/applications/twindesk.desktop || test -e /etc/nixdaw/inputs/twindesk")
    check("TwinDesk is on the image only when it is chosen", (status == 0) == wanted)
    if not wanted:
        return
    status, out = sh("test -e /etc/nixdaw/inputs/twindesk/flake.nix && stat -c '%U %G %A' /run/wrappers/bin/twindesk-linuxhelper")
    check("only this person can run TwinDesk's input helper", status == 0 and out.split()[:2] == ["nixos", "input"] and "s" in out.split()[2][4:7] and out.split()[2][7:] == "---", out.strip())
    status, out = sh("sudo iptables -S nixos-fw; systemctl is-active twindesk-vcam")
    check("TwinDesk's ports are open and its camera is ready", status == 0 and "47800" in out and "47801" in out, " ".join(out.split())[-300:])
    sh("systemd-run --user --collect --unit=twindesk-test /run/current-system/sw/bin/twindesk", 60)
    status, out = sh("for i in $(seq 1 60); do ss -Hltn | grep -q ':47800 ' && break; sleep 3; done; ss -Hltn | grep ':47800 '; systemctl --user is-active twindesk-test", 300)
    check("TwinDesk starts and waits for your other devices", status == 0 and ":47800 " in out, " ".join(out.split())[-200:])
    time.sleep(10 * slow)
    qmp.screenshot(os.path.join(out_dir, "twindesk.png"))
    # Ask the program itself to quit. `systemctl stop` ends its helper processes at the same moment, and
    # Electron without those stops with a crash report.
    status, out = sh("kill $(systemctl --user show -P MainPID twindesk-test); for i in $(seq 1 20); do systemctl --user is-active -q twindesk-test || break; sleep 1; done; ! systemctl --user is-active twindesk-test", 60)
    check("TwinDesk quits when it is asked to", status == 0, out.strip())
    sh("systemctl --user stop twindesk-test; rm -rf ~/.config/MacShare")


def check_custom(sh, check, path):
    """The person's own NixOS settings. A line "# check: COMMAND" in them is run on the started system."""
    here = os.path.dirname(os.path.abspath(path)) if path else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
    with open(os.path.join(here, "payload", "custom.nix")) as f:
        commands = re.findall(r"^\s*# check: (.+)$", f.read(), re.M)
    check("your own NixOS settings are on the image", sh("test -s /etc/nixdaw/flake/payload/custom.nix")[0] == 0)
    for command in commands[:20]:
        status, out = sh(command)
        check(f"your own check: {command[:60]}", status == 0, " ".join(out.split())[-200:])


def load_profile(path=None):
    here = os.path.dirname(os.path.abspath(__file__))
    path = path or os.path.join(here, "..", "profile.json")
    with open(path) as f:
        given = json.load(f)
    merged = rules.merge(rules.DEFAULTS, given)
    # as modules/file-manager.nix does
    if merged["fileManager"] in ("nautilus", "thunar"):
        merged["fileManager"] = {"gnome": "nautilus", "plasma": "dolphin", "xfce": "thunar"}[merged["desktop"]]
    place = ("plasma", "gnome", "xfce").index(merged["desktop"])
    with open(os.path.join(here, "..", "lib", "looks.json")) as f:
        twins = {name: same[place] for same in json.load(f)["twins"] for name in same if name != same[place]}
    chosen, pins = FOLDERS[merged["fileManager"]], merged["taskbar"]["pinned"]
    if chosen in pins:
        twins.pop(chosen, None)
    else:
        twins.update(dict.fromkeys(FOLDERS.values(), chosen))
    if merged["fileManager"] != "rustyfiles":
        twins[FOLDERS["rustyfiles"]] = chosen
    merged["taskbar"] = {"pinned": list(dict.fromkeys(twins.get(pin, pin) for pin in merged["taskbar"]["pinned"]))}
    return merged


def choose_entry(qmp, number, picture, countdown):
    """Pick an entry of the start menu with the arrow keys. The computer waits until this can press them, or the
    menu could be gone before the first one. How long the menu takes to appear is not known, so "up" is pressed
    until it must be there: that changes nothing on the first entry. In the BIOS menu a key does not stop the
    countdown but starts it again."""
    qmp.cmd("cont")
    pause = min(3, countdown * 0.4)
    for _ in range(round(50 / pause)):
        qmp.keys("up")
        time.sleep(pause)
    for _ in range(number):
        qmp.keys("down")
        time.sleep(pause)
    qmp.screenshot(picture)
    qmp.keys("ret")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("iso")
    ap.add_argument("--ovmf", required=True, help="folder with FV/OVMF_CODE.fd and FV/OVMF_VARS.fd")
    ap.add_argument("--qemu", default="qemu-system-x86_64")
    ap.add_argument("--out", default="test-output")
    ap.add_argument("--memory", default="4608")
    ap.add_argument("--profile", help="the profile.json the ISO was built from (default: the project's)")
    ap.add_argument("--firmware", choices=("uefi", "bios"), default="uefi")
    ap.add_argument("--result", help="write the outcome of every check to this JSON file")
    ap.add_argument("--quick", action="store_true", help="only boot, desktop, sound and no failed services")
    ap.add_argument("--entry", type=int, default=0, metavar="NUMBER",
                    help="choose this one of the entries after the first in the start menu, from 1")
    ap.add_argument("--keep", action="store_true", help="leave the VM running and print how to reach it")
    args = ap.parse_args()

    profile = load_profile(args.profile)
    extra = rules.menu(profile)
    if not 0 <= args.entry <= len(extra):
        ap.error(f"the profile has {len(extra)} extra entries")
    entry = extra[args.entry - 1] if args.entry else {}
    profile["kernel"] = entry.get("kernel", profile["kernel"])
    os.makedirs(args.out, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="nixdaw-test-")
    nvram = os.path.join(tmp, "vars.fd")
    shutil.copy(os.path.join(args.ovmf, "FV/OVMF_VARS.fd"), nvram)
    os.chmod(nvram, 0o644)
    serial_path, qmp_path = os.path.join(tmp, "serial"), os.path.join(tmp, "qmp")

    kvm = os.access("/dev/kvm", os.R_OK | os.W_OK)
    slow = 1 if kvm else 6  # plain emulation is several times slower
    qemu = [
        args.qemu,
        "-machine", "q35",
        "-accel", "kvm" if kvm else "tcg,thread=multi,tb-size=512",
        "-cpu", "host" if kvm else "max",
        "-smp", "2" if not kvm else "4",
        "-m", args.memory,
        # Ask systemd for a login on the serial port, whatever the ISO's boot menu says.
        "-smbios", "type=11,value=io.systemd.credential:getty.ttys.serial=ttyS0",
        "-cdrom", args.iso,
        "-vga", "none", "-device", "virtio-vga,xres=1280,yres=800",
        "-device", "qemu-xhci", "-device", "usb-tablet",
        "-audiodev", "none,id=snd", "-device", "intel-hda", "-device", "hda-duplex,audiodev=snd",
        "-nic", "user,model=virtio-net-pci",
        "-display", "none",
        "-serial", f"unix:{serial_path},server=on,wait=off",
        "-qmp", f"unix:{qmp_path},server=on,wait=off",
    ]
    if args.firmware == "uefi":
        qemu += [
            "-drive", f"if=pflash,format=raw,readonly=on,file={args.ovmf}/FV/OVMF_CODE.fd",
            "-drive", f"if=pflash,format=raw,file={nvram}",
        ]
    if entry:
        qemu.append("-S")  # choose_entry lets it start
    print("KVM" if kvm else "no KVM: emulating, this is slow", flush=True)
    proc = subprocess.Popen(qemu)
    results = []
    started = time.time()

    def check(name, ok, detail=""):
        results.append({"name": name, "ok": bool(ok), "detail": str(detail)[:400]})
        print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f": {detail}" if detail else ""), flush=True)

    try:
        for _ in range(100):
            if os.path.exists(serial_path) and os.path.exists(qmp_path):
                break
            time.sleep(0.2)
        qmp = Qmp(qmp_path)
        if entry:
            choose_entry(qmp, args.entry, os.path.join(args.out, "menu.png"), profile["boot"]["timeout"])
        # Not before: the BIOS menu also goes to the serial port, and stands still when nobody reads there.
        serial = Serial(serial_path, os.path.join(args.out, "serial.log"))

        serial.read_until(r"nixos@[\w-]+:", 300 * slow)
        check("boots to a login", True, f"{time.time() - started:.0f}s")
        serial.run("stty -echo cols 200; export PS1= PAGER=cat SYSTEMD_PAGER=cat", 60 * slow)

        def sh(command, timeout=60):
            return serial.run(command, timeout * slow)

        status, out = sh("test -d /sys/firmware/efi && echo uefi || echo bios")
        check("starts through the chosen firmware", args.firmware in out, out.strip())

        status, out = sh("uname -r")
        check("kernel", status == 0 and ("-zen" in out) == (profile["kernel"] == "zen"), out.splitlines()[-1] if out else "")

        if extra:
            # Only the system of the first entry holds the others.
            status, _ = sh("ls -A /run/current-system/specialisation | grep -q .")
            _, out = sh("cat /proc/cmdline")
            check(f"the chosen start entry runs: {entry.get('name', 'the first')}",
                  (status == 0) == (not entry) and set(entry.get("parameters", [])) <= set(out.split()), out.strip()[-200:])

        status, out = sh("cat /proc/nixdaw")
        check("example module loaded", status == 0 and "release:" in out, " ".join(out.split()))

        status, out = sh("ls -l /dev/ntsync")
        check("/dev/ntsync exists", status == 0, out.strip())

        status, out = sh("sudo cat /sys/kernel/debug/sched/preempt")
        check("preemption model", status == 0 and ("(full)" in out or "(lazy)" in out), out.strip())

        status, out = sh("cat /sys/module/drm/parameters/panic_screen")
        check("panic screen is a QR code", "qr_code" in out, out.strip())

        windows = profile["windows"]["enable"]
        status, out = sh("cat /proc/sys/fs/binfmt_misc/windows-exe | head -3")
        check(".exe files start in Wine" if windows else "Wine is left out, as the profile says",
              ("enabled" in out) == windows, " ".join(out.split()))

        # Wait for the desktop.
        desktop = profile["desktop"]
        # The program of the desktop, and what is there only when it is ready.
        shell, ready = {
            "gnome": ("pgrep -o -u $USER -f 'bin/[.]?gnome-shell'", "gnome-extensions list --active | grep -q dash-to-dock"),
            "plasma": ("pgrep -o -u $USER -f 'bin/[.]?plasmashell'", "grep -q launchers= ~/.config/plasma-org.kde.plasma.desktop-appletsrc"),
            "xfce": ("pgrep -o -u $USER -f '^xfce4-panel'", "pgrep -u $USER -f 'panel/plugins/libdocklike' >/dev/null"),
        }[desktop]
        status, out = sh(f"for i in $(seq 1 120); do {shell} >/dev/null && break; sleep 5; done; {shell}", 700)
        # The program starts long before the desktop is there, above all on a slow computer.
        sh(f"for i in $(seq 1 100); do {ready} 2>/dev/null && break; sleep 3; done", 330)
        end, drawn = time.time() + 120 * slow, 0
        while time.time() < end and drawn < 0.5:
            time.sleep(5)
            drawn = qmp.drawn(os.path.join(tmp, "screen.ppm"))
        check(f"the {dict(gnome='GNOME', plasma='Plasma', xfce='XFCE')[desktop]} desktop is on the screen", status == 0 and drawn >= 0.5, f"{drawn:.0%} drawn")
        time.sleep(5 * slow)
        qmp.screenshot(os.path.join(args.out, "desktop.png"))
        # What the taskbar starts gets its PATH from here.
        status, out = sh("tr '\\0' '\\n' < /proc/$(" + shell + ")/environ | grep ^PATH=")
        check("programs started from the taskbar find the others", "/run/current-system/sw/bin" in out, out[-160:])

        if desktop == "gnome":
            check_gnome(sh, check, profile["theme"])

        pipewire = profile["audio"]["server"] == "pipewire"
        if pipewire:
            status, out = sh("systemctl --user is-active pipewire.socket pipewire wireplumber; pw-metadata -n settings 0 2>/dev/null | grep -E 'clock.(rate|quantum)'", 120)
            check("PipeWire is running", "active" in out and "clock.quantum" in out, " ".join(out.split()))

            # Inside a VM PipeWire raises the quantum to at least 1024 by itself, so check the file.
            status, out = sh("cat /etc/pipewire/pipewire.conf.d/92-nixdaw-latency.conf")
            quantum = profile["audio"].get("quantum", 128)
            wanted = {"quantum": quantum, "min-quantum": profile["audio"]["minQuantum"], "max-quantum": profile["audio"]["maxQuantum"]}
            check("latency settings are installed", all(re.search(rf'default.clock.{name}"?\s*[:=]\s*{value}\b', out) for name, value in wanted.items()), " ".join(out.split()))
        else:
            status, out = sh("systemctl is-active jack; jack_lsp", 120)
            check("the JACK server owns the sound card", status == 0 and "system:playback_1" in out, " ".join(out.split())[:200])

        status, out = sh("ls /run/current-system/sw/lib/lv2 | head -5; ls /run/current-system/sw/lib/lv2 | wc -l")
        check("audio plugins are visible", status == 0 and "lv2" in out, " ".join(out.split()))

        if windows:
            status, out = sh("wine --version")
            check("Wine version", status == 0, out.strip().splitlines()[-1] if out else "")

        check_programs(sh, check, profile)
        check_sound(sh, check, profile)
        check_more(sh, check, qmp, args.out, slow, profile)
        check_choices(sh, check, profile)
        if profile["customModule"]:
            check_custom(sh, check, args.profile)

        status, out = sh("ls /etc/nixdaw/apps 2>/dev/null")
        if args.quick:
            out = ""
        if "hello-console.exe" in out:
            env = "export WINEDLLOVERRIDES='mscoree,mshtml=' WINEDEBUG=-all"
            status, out = sh(f"{env}; nixdaw-wine /etc/nixdaw/apps/hello-console.exe", 600)
            check("SDK console sample runs through Wine", status == 0 and "Hello" in out, out.strip()[-200:])

            status, out = sh("ls ~/.wine/drive_c/users/*/AppData/Local/Microsoft/Windows/Fonts/")
            check("Selawik font is in the Wine prefix", "selawk.ttf" in out, " ".join(out.split()))

            status, out = sh("cp /etc/nixdaw/apps/hello-console.exe /tmp/direct.exe && chmod 755 /tmp/direct.exe && /tmp/direct.exe", 300)
            check("running ./program.exe works", status == 0 and "Hello" in out, out.strip()[-200:])

        if not args.quick and sh("test -e /etc/nixdaw/apps/gallery.exe")[0] == 0:
            sh("systemd-run --user --collect --setenv=WINEDEBUG=-all --setenv=WINEDLLOVERRIDES=mscoree,mshtml= /run/current-system/sw/bin/nixdaw-wine /etc/nixdaw/apps/gallery.exe", 60)
            status, out = sh("for i in $(seq 1 60); do pgrep -f 'gallery[.]exe' >/dev/null && break; sleep 3; done; pgrep -f 'gallery[.]exe'", 300)
            time.sleep(25 * slow)
            qmp.screenshot(os.path.join(args.out, "sdk-gallery.png"))
            status, _ = sh("pgrep -f 'gallery[.]exe'")
            check("SDK gallery window stays open", status == 0)
            # Count while a Windows program is running: wineserver exits soon after the last one.
            status, out = sh("ls -l /proc/$(pgrep -o wineserver)/fd | grep -c /dev/ntsync")
            check("Wine uses NTSYNC", any(int(n) > 0 for n in re.findall(r"^\d+$", out, re.M)), " ".join(out.split()))
            sh("pkill -f 'gallery[.]exe'; true")

        check_branding(sh, check, profile["branding"], desktop)
        if not args.quick:
            check_tuning(sh, check, profile)
            if pipewire:
                check_latency_checker(sh, check, qmp, args.out, slow, desktop)
                check_latency_tray(sh, check, qmp, args.out, slow, profile["tray"]["latencyChecker"])
            check_desktop(sh, check, qmp, args.out, slow, profile)
            check_twindesk(sh, check, qmp, args.out, slow, profile["twinDesk"])
            check_smooth(sh, check, profile["smooth"])

        if profile["windows"]["enable"] and profile["windows"]["installLive"]:
            check_first_start(sh, check, qmp, args.out, slow, profile)

        status, out = sh("systemctl --failed --no-legend; systemctl --user --failed --no-legend")
        failed = [line for line in out.splitlines() if line.strip()]
        if not kvm:
            # Without KVM the splash screen can exceed its 40 s start limit. Not an image fault.
            splash = [line for line in failed if "plasma-ksplash.service" in line]
            if splash:
                print("[note] ignoring plasma-ksplash start timeout (emulation is slow)")
                failed = [line for line in failed if line not in splash]
        firmware = [line for line in failed if "fwupd-refresh" in line]
        if firmware:  # it fetches the list of firmware updates, which says nothing about the image when there is no internet
            _, out = sh("journalctl -b -u fwupd-refresh --no-pager | grep -iE 'download|resolve|connect|network|proxy' | tail -3")
            if out.strip():
                print(f"[note] ignoring fwupd-refresh, which needs internet: {' '.join(out.split())[-200:]}")
                failed = [line for line in failed if line not in firmware]
        _, out = sh("sudo coredumpctl list --no-legend --no-pager 2>/dev/null | grep -o '/nix/store/[^ ]*'")
        crashed = [line.rsplit("/", 1)[-1] for line in out.split() if line.startswith("/nix/store/")]
        check("no program crashed, the desktop included", not crashed, " ".join(crashed))
        if crashed:  # "wine-preloader" alone does not say which Windows program it was
            _, out = sh("sudo coredumpctl info --no-pager 2>/dev/null | grep -E '^ *(Timestamp|Signal|Command Line|Executable|Unit|User Unit):|^ *#[0-9]+ '", 120)
            print(out, flush=True)
        check("no failed services", not failed, " ".join(" ".join(failed).split()))

        if args.keep:
            serial.sock.close()
            qmp.file.close()
            qmp.sock.close()
            print(f"VM still running (pid {proc.pid}); serial: {serial_path}; QMP: {qmp_path}; press Ctrl+C to stop", flush=True)
            proc.wait()
    except (TimeoutError, RuntimeError) as e:
        check("test ran to the end", False, str(e))
        try:
            qmp.sock.settimeout(20)  # the monitor has room for one connection, so not a second one
            qmp.screenshot(os.path.join(args.out, "failure.png"))
        except (OSError, ValueError, NameError):
            pass
    finally:
        proc.terminate()
        try:
            proc.wait(20)
        except subprocess.TimeoutExpired:
            proc.kill()
        shutil.rmtree(tmp, ignore_errors=True)

    passed = sum(r["ok"] for r in results)
    failed = len(results) - passed
    if args.result:
        with open(args.result, "w") as f:
            json.dump({"iso": os.path.basename(args.iso), "firmware": args.firmware, "quick": args.quick, "entry": entry.get("name"),
                       "kvm": kvm, "passed": passed, "failed": failed, "checks": results}, f, indent=2)
    print(f"{passed} passed, {failed} failed")
    return 0 if results and not failed else 1


if __name__ == "__main__":
    sys.exit(main())

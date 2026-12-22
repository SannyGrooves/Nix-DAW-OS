#!/usr/bin/env python3
"""Show what can delay audio on this computer.

Usage: nixdaw-latency-check [--seconds N]        (with sudo, it also times wake-ups)
"""
import argparse
import glob
import os
import re
import resource
import shutil
import subprocess
import time


def parse_counts(text):
    """Read /proc/interrupts or /proc/softirqs into {source: [count per core]}."""
    lines = text.splitlines()
    cores = len(lines[0].split()) if lines else 0
    counts = {}
    for line in lines[1:]:
        label, _, rest = line.partition(":")
        fields = rest.split()
        values = []
        for field in fields[:cores]:
            if not field.isdigit():
                break
            values.append(int(field))
        if len(values) != cores:
            continue  # totals such as ERR have one column only
        label = label.strip()
        description = rest.split(None, cores)[cores:]
        if description:
            name = description[0].strip()
            if label.isdigit():  # "IO-APIC   1-edge      i8042": the device is the last part
                name = re.split(r"\s{2,}", name)[-1]
            label = f"{label} {name}"
        counts[label] = values
    return counts


def rates(before, after, seconds):
    """Events per second between two readings, busiest source first."""
    rows = []
    for source, values in after.items():
        old = before.get(source, [0] * len(values))
        per_core = [(new - was) / seconds for new, was in zip(values, old)]
        total = sum(per_core)
        if total > 0:
            rows.append((source, total, per_core))
    return sorted(rows, key=lambda row: -row[1])


def parse_cyclictest(text):
    """Return (core, minimum, average, maximum) in microseconds."""
    pattern = re.compile(r"T:\s*(\d+).*Min:\s*(\d+).*Avg:\s*(\d+).*Max:\s*(\d+)")
    return [tuple(int(g) for g in m.groups()) for m in map(pattern.match, text.splitlines()) if m]


def verdict(worst_us, buffer, rate):
    period_us = buffer / rate * 1_000_000
    if worst_us >= period_us:
        return "too slow"
    return "tight" if worst_us >= period_us / 2 else "fine"


def read(path, default="not available"):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return default


def run(command):
    if not shutil.which(command[0]):
        return ""
    return subprocess.run(command, capture_output=True, text=True, check=False).stdout


def limit(kind):
    value = resource.getrlimit(kind)[0]
    return "unlimited" if value == resource.RLIM_INFINITY else str(value)


def section(title):
    print(f"\n== {title}")


def report_settings():
    section("Kernel")
    print("release:    ", os.uname().release)
    words = read("/proc/cmdline", "").split()
    tuning = [w for w in words if w.startswith(("preempt", "threadirqs", "rcu", "nohz"))]
    print("boot tuning:", " ".join(tuning) or "none")
    cpufreq = "/sys/devices/system/cpu/cpu0/cpufreq/"
    print("governor:   ", read(cpufreq + "scaling_governor"))
    print("preference: ", read(cpufreq + "energy_performance_preference"))
    status = run(["nixdaw-dawmode", "status"])
    active = re.search(r'"active": (true|false)', status)
    print("DAW mode:   ", {"true": "on", "false": "off"}.get(active and active.group(1), "service not running"))

    if os.geteuid() != 0:
        section("Your permissions (need: audio group, realtime 95)")
        print("groups:     ", run(["id", "-nG"]).strip())
        print("realtime:   ", limit(resource.RLIMIT_RTPRIO))
        print("nice:       ", limit(resource.RLIMIT_NICE), "(39 means down to -19)")
        print("locked mem: ", limit(resource.RLIMIT_MEMLOCK))


def report_interrupt_threads():
    section("Sound interrupt threads (priority; DAW mode raises them to 90)")
    for path in glob.glob("/proc/[0-9]*"):
        name = read(path + "/comm", "")
        if re.match(r"irq/\d+-(.*snd|xhci|ehci|ohci|uhci|sof-|AudioDSP|firewire)", name):
            print(f"{os.sched_getparam(int(path[6:])).sched_priority:3d}  {name}")


def report_noise(seconds):
    sources = ("/proc/interrupts", "/proc/softirqs")
    before = [parse_counts(read(p, "")) for p in sources]
    time.sleep(seconds)
    after = [parse_counts(read(p, "")) for p in sources]
    # Softirqs and interrupt handlers are what Windows would count as ISRs and DPCs.
    for title, was, now in zip(("Interrupts", "Softirqs (the nearest thing to DPCs)"), before, after):
        section(f"{title} per second, over {seconds} s")
        rows = rates(was, now, seconds)
        for source, total, per_core in rows[:8]:
            print(f"{total:9.0f}  {source[:40]:40}  per core: " + " ".join(f"{v:.0f}" for v in per_core))
        print(f"{sum(r[1] for r in rows):9.0f}  all of them")


def report_wakeups(seconds):
    section("Wake-up time of a realtime thread on each core")
    if os.geteuid() != 0:
        print("run with sudo to measure this")
        return
    output = run(["cyclictest", "--mlockall", "--smp", "--priority=95", "--interval=200",
                  "--distance=0", "--quiet", f"--duration={seconds}"])
    rows = parse_cyclictest(output)
    if not rows:
        print("cyclictest gave no result")
        return
    for core, minimum, average, maximum in rows:
        print(f"core {core:2d}: average {average:5d} us, worst {maximum:6d} us")
    worst = max(r[3] for r in rows)
    for buffer in (64, 128, 256):
        print(f"{buffer:4d} samples at 48 kHz = {buffer / 48:.1f} ms: {verdict(worst, buffer, 48000)}")
    print("Measure while your heaviest project plays; an idle computer looks better than it is.")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seconds", type=int, default=10, help="how long to measure (default 10)")
    seconds = max(1, parser.parse_args().seconds)
    report_settings()
    report_interrupt_threads()
    report_noise(seconds)
    report_wakeups(seconds)


if __name__ == "__main__":
    main()

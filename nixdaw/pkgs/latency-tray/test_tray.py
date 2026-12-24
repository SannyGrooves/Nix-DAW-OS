"""What the tray menu says. Runs the built program in --status mode against made-up files."""
import json
import os
import subprocess
import tempfile
import threading
import unittest

TRAY = os.environ["TRAY"]

SOFTIRQS = """                    CPU0       CPU1
       TIMER:       {a}        200
         RCU:        300        400
"""
INTERRUPTS = """           CPU0       CPU1
 24:         {a}          5  IO-APIC   5-edge      snd
ERR:          7
"""


def write(folder, name, text):
    path = os.path.join(folder, name)
    with open(path + ".new", "w") as f:
        f.write(text)
    os.replace(path + ".new", path)


# What queued the DPCs, busiest first: name, and whether it is a driver.
SOURCES = (("timer or processor interrupt", False), ("kworker/u8:3", False), ("irq/45-snd_hda_intel", True))


def report(verdict="fine", thread="reaper", sources=SOURCES):
    return json.dumps({
        "when": "2026-12-22 16:00", "verdict": verdict, "audio": {"buffer_ms": 2.67},
        "dpc": {"top": {"thread": thread, "count": 9} if thread else None,
                "sources": [{"name": name, "driver": driver, "count": 5} for name, driver in sources]},
    })


class Status(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.proc = os.path.join(self.folder.name, "proc")
        self.reports = os.path.join(self.folder.name, "reports")
        os.mkdir(self.proc)
        os.mkdir(self.reports)
        write(self.proc, "softirqs", SOFTIRQS.format(a=100))
        write(self.proc, "interrupts", INTERRUPTS.format(a=10))

    def tearDown(self):
        self.folder.cleanup()

    def status(self, interval=100):
        done = subprocess.run(
            [TRAY, "--status", "--proc", self.proc, "--reports", self.reports, "--interval", str(interval)],
            capture_output=True, text=True, timeout=30, check=True)
        return done.stdout

    def test_it_says_so_when_nothing_was_checked_yet(self):
        self.assertIn("Last check: none yet", self.status())

    def test_the_last_report_is_summed_up(self):
        write(self.reports, "2026-12-22_160000.json", report())
        write(self.reports, "2026-12-22_160000.html", "<p>")
        out = self.status()
        self.assertIn("Last check: fine at 2.67 ms (2026-12-22 16:00)", out)
        self.assertIn("Most DPCs: thread reaper, driver irq/45-snd_hda_intel", out)
        self.assertIn("page=" + os.path.join(self.reports, "2026-12-22_160000.html"), out)

    def test_a_kernel_thread_is_not_called_a_driver(self):
        write(self.reports, "2026-12-22_160000.json", report(sources=SOURCES[:2]))
        write(self.reports, "2026-12-22_160000.html", "<p>")
        out = self.status()
        self.assertIn("Most DPCs: thread reaper\n", out)
        self.assertNotIn("driver", out)

    def test_the_newest_finished_report_counts(self):
        write(self.reports, "2026-12-21_100000.json", report(verdict="tight"))
        write(self.reports, "2026-12-21_100000.html", "<p>")
        write(self.reports, "2026-12-22_100000.json", report(verdict="too slow", thread=None, sources=()))
        write(self.reports, "2026-12-22_100000.html", "<p>")
        write(self.reports, "2026-12-23_100000.json", "")  # a check that did not finish has no page
        out = self.status()
        self.assertIn("Last check: too slow", out)
        self.assertNotIn("Most DPCs", out)

    def test_the_rate_is_what_happened_while_the_menu_was_open(self):
        # The program reads softirqs first and then interrupts. A pipe in the place of interrupts lets the
        # test wait for that first reading, however long the program needs to start on a busy computer.
        interrupts = os.path.join(self.proc, "interrupts")
        os.remove(interrupts)
        os.mkfifo(interrupts)

        def later():
            with open(interrupts, "w") as first:  # waits until the program opens it
                write(self.proc, "softirqs", SOFTIRQS.format(a=2100))
                write(self.proc, "interrupts", INTERRUPTS.format(a=510))
                first.write(INTERRUPTS.format(a=10))

        writer = threading.Thread(target=later, daemon=True)
        writer.start()
        out = self.status(interval=1000)
        writer.join(10)
        self.assertIn("Softirqs: 2000 per second, interrupts 500 per second", out)


if __name__ == "__main__":
    unittest.main()

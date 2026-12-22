"""Turn what Nix reports while it builds into one bar that a person can read.

Nix writes a line of JSON for every event (--log-format internal-json). The numbers used
here are the kinds of activity and result in Nix's own source, logging.hh.
"""
import json
import re
import time

TRANSFER, COPY_PATHS, BUILDS, BUILD = 101, 103, 104, 105  # activities
LOG_LINE, PROGRESS, EXPECTED = 101, 105, 106  # results
PACKING = re.compile(r"Packing \[[#-]+\] (\d+)%  (.*)")
WRITING = re.compile(r"xorriso : UPDATE :\s+([\d.]+)% done(?:, estimate finish .*)?")
GIB, MIB = 1024 ** 3, 1024 ** 2


def size(count):
    return f"{count / GIB:.1f} GiB" if count >= GIB else f"{count / MIB:.0f} MiB"


def short(path):
    """/nix/store/HASH-name.drv -> name"""
    return re.sub(r"^.*/[a-z0-9]{32}-|\.drv$", "", path)


class Build:
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.kinds, self.names, self.numbers, self.expected = {}, {}, {}, {}
        self.finished = {TRANSFER: 0}  # bytes of downloads that ended
        self.phase = None  # (percent, text) from the ISO's own build
        self.told, self.when = None, float("-inf")

    def read(self, line):
        """One line from Nix. Returns the lines to show in the log."""
        if not line.startswith("@nix "):
            return [line.rstrip("\n")] if line.strip() else []
        try:
            event = json.loads(line[5:])
        except ValueError:
            return []
        action, number = event.get("action"), event.get("id")
        if action == "msg":
            text = re.sub(r"\x1b\[[0-9;]*m", "", event.get("msg", ""))
            return text.splitlines() if event.get("level", 0) <= 3 else []
        if action == "start":
            self.kinds[number] = event.get("type")
            if event.get("type") == BUILD:
                self.names[number] = short(event["fields"][0])
                return [f"building {self.names[number]}"]
        elif action == "stop":
            if self.kinds.get(number) == TRANSFER:
                self.finished[TRANSFER] += self.numbers.get(number, [0])[0]
            if number in self.names:
                del self.names[number]
                self.phase = None
            if self.kinds.pop(number, None) not in (COPY_PATHS, BUILDS):
                self.numbers.pop(number, None)
        elif action == "result":
            fields = event.get("fields", [])
            if event.get("type") == PROGRESS:
                self.numbers[number] = fields
            elif event.get("type") == EXPECTED:
                self.expected.setdefault(fields[0], {})[number] = fields[1]
            elif event.get("type") == LOG_LINE:
                return self._log(number, str(fields[0]))
        return []

    def _log(self, number, text):
        text = re.sub(r"\x1b\[[0-9;]*m", "", text)
        packing, writing = PACKING.fullmatch(text), WRITING.fullmatch(text.strip())
        if packing:
            self.phase = (int(packing[1]), "Packing the system: " + packing[2])
        elif writing:
            self.phase = (int(float(writing[1])), "Writing the ISO file")
        return [f"{self.names.get(number, 'nix')}> {text}"]

    def _sum(self, kind):
        """done and expected over all activities of one kind"""
        rows = [n for i, n in self.numbers.items() if self.kinds.get(i) == kind]
        return sum(r[0] for r in rows), sum(r[1] for r in rows)

    def state(self):
        if self.phase:
            return {"percent": self.phase[0], "text": self.phase[1]}
        copied, copies = self._sum(COPY_PATHS)
        built, builds = self._sum(BUILDS)
        if copied < copies:
            fetched = self.finished[TRANSFER] + self._sum(TRANSFER)[0]
            total = max(fetched, sum(self.expected.get(TRANSFER, {}).values()))
            text = f"Downloading: {copied} of {copies} packages"
            if not total:
                return {"percent": copied * 100 // copies, "text": text}
            return {"percent": fetched * 100 // total, "text": f"{text}, {size(fetched)} of {size(total)}"}
        if built < builds:
            busy = ", ".join(list(self.names.values())[:3])
            return {"percent": built * 100 // builds, "text": f"Building: {built} of {builds} parts" + (f". Now: {busy}" if busy else "")}
        return None

    def changed(self):
        """The state, when there is something new to say; at most twice a second."""
        now = self.clock()
        if now - self.when < 0.5:
            return None
        state = self.state()
        if state is None or state == self.told:
            return None
        self.told, self.when = state, now
        return state

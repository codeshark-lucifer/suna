import os
import queue
import re
import subprocess
import sys
from collections import deque
from threading import Thread

from .config import ROOT

TTS = """$ErrorActionPreference='Stop'
[Console]::InputEncoding=[Text.Encoding]::UTF8
Add-Type -AssemblyName System.Speech
$s=New-Object System.Speech.Synthesis.SpeechSynthesizer
while ($null -ne ($line=[Console]::In.ReadLine())) { $s.Speak($line) }
"""


def listen(events, preferences):
    env = os.environ.copy()
    for key, name in (("engine", "SUNA_STT"), ("language", "SUNA_LANGUAGE")):
        if preferences[key] != "Environment":
            env[name] = preferences[key]
    proc = subprocess.Popen([sys.executable, "-u", "-X", "utf8", "-m", "suna.voice"],
                            cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, encoding="utf-8", errors="replace",
                            creationflags=subprocess.CREATE_NO_WINDOW)

    def read():
        errors = deque(maxlen=4)
        drain = Thread(target=errors.extend, args=(proc.stderr,), daemon=True)
        drain.start()
        for line in proc.stdout:
            events.put((proc, "voice", line.strip()))
        drain.join()
        events.put((proc, "closed", "".join(errors)))

    Thread(target=read, daemon=True).start()
    return proc


class Speaker:
    def __init__(self, stop, warn):
        self.stop = stop
        self.warn = warn
        self.lines = queue.Queue()
        self.proc = None
        self.pending = ""
        self.thread = Thread(target=self.run, daemon=True)
        self.thread.start()

    def feed(self, chunk):
        self.pending += chunk
        if re.search(r"[.!?]\s|\n", self.pending) or len(self.pending) >= 180 and " " in self.pending:
            cut = max(self.pending.rfind(" "), self.pending.rfind("\n")) + 1
            self.lines.put(self.pending[:cut])
            self.pending = self.pending[cut:]

    def finish(self):
        self.lines.put(self.pending)
        self.lines.put(None)
        self.thread.join()

    def cancel(self):
        self.lines.put(None)
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()

    def run(self):
        try:
            for line in iter(self.lines.get, None):
                if self.stop.is_set():
                    break
                if not line.strip():
                    continue
                if not self.proc:
                    self.proc = subprocess.Popen(["powershell", "-NoProfile", "-Command", TTS],
                        stdin=subprocess.PIPE, creationflags=subprocess.CREATE_NO_WINDOW)
                if self.stop.is_set():
                    self.cancel()
                    break
                self.proc.stdin.write((" ".join(line.split()) + "\n").encode())
                self.proc.stdin.flush()
            if self.proc:
                self.proc.stdin.close()
                if self.proc.wait() and not self.stop.is_set():
                    self.warn("Windows speech failed.")
        except OSError as exc:
            self.warn(str(exc))
            self.cancel()

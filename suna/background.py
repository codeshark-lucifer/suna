"""Window-scoped virtual pointer. Never sends global mouse or keyboard input."""
import ctypes as c
from ctypes import wintypes as win
import json
import os
from pathlib import Path
import re
import subprocess
from threading import Timer


def windows():
    user = c.windll.user32
    result = []

    @c.WINFUNCTYPE(win.BOOL, win.HWND, win.LPARAM)
    def visit(handle, _):
        hwnd = win.HWND(handle)
        pid = win.DWORD()
        user.GetWindowThreadProcessId(hwnd, c.byref(pid))
        if pid.value != os.getpid() and user.IsWindowVisible(hwnd):
            title = c.create_unicode_buffer(1024)
            if user.GetWindowTextW(hwnd, title, len(title)):
                result.append(dict(hwnd=handle, pid=pid.value, title=title.value))
        return True

    user.EnumWindows(visit, 0)
    return result


def bridge(window, stop, control=None, text=""):
    from . import native_controls
    if stop.is_set():
        raise InterruptedError("Cancelled.")
    if control and "native" in control:
        return native_controls.apply(window, control, text, stop)
    script = Path(__file__).with_suffix(".ps1").read_text(encoding="utf8")
    request = dict(window, operation="list" if control is None else "apply", text=text)
    request.update(control or {})
    with subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          creationflags=subprocess.CREATE_NO_WINDOW) as proc:
        timer = Timer(15, proc.kill)
        timer.start()
        try:
            proc.stdin.write(json.dumps(request).encode("ascii") + b"\n")
            proc.stdin.flush()
            if control is not None:
                if proc.stdout.readline().strip() == b"ready" and not stop.is_set():
                    proc.stdin.write(b"execute\n")
                    proc.stdin.flush()
            output, error = proc.communicate()
        finally:
            timer.cancel()
        if stop.is_set():
            raise InterruptedError("Cancelled.")
        if proc.returncode:
            detail = error.decode("utf8", "replace").splitlines()
            raise RuntimeError(detail[0] if detail else "Window did not respond. Check it before retrying.")
        if control is None:
            return json.loads(output) or native_controls.controls(window)
        if output.strip() != b"ok":
            raise RuntimeError("No confirmation from the target window.")


def describe(control):
    return f"{control['label']} ({control['kind']}, {control['method']})"


def match(controls, name):
    if re.fullmatch(r"#\d+", name):
        index = int(name[1:]) - 1
        if 0 <= index < len(controls):
            return controls[index]
        raise ValueError("Unknown control number.")
    found = [item for item in controls if item["label"].casefold() == name.casefold()]
    if len(found) != 1:
        raise ValueError("No unique match. Use List controls, then a number such as #2.")
    return found[0]


class Pointer:
    def __init__(self, window):
        self.window = window
        self.current = None
        self.listed = []

    def run(self, goal, stop, approve, status):
        command = re.sub(r"^(?:please\s+)?", "", goal.strip(), flags=re.I)
        status("Checking controls in " + self.window["title"])
        controls = bridge(self.window, stop)
        if not controls:
            return "No supported controls. Restore the window or use Desktop mode."
        if command.lower().rstrip(".?!") in ("list controls", "show controls", "list buttons"):
            self.listed = controls
            return "\n".join(f"#{n}  {describe(item)}" for n, item in enumerate(controls, 1))

        def resolve(name):
            name = name.strip().removesuffix(".").strip('"')
            if name.startswith("#"):
                if not self.listed:
                    raise ValueError("Use List controls before choosing a number.")
                return match(self.listed, name)
            return match(controls, name)

        click = re.fullmatch(r"(click|select|toggle|point to|move to)(?: on)?(?: (.+))?", command.rstrip(".?!"), re.I)
        typing = re.fullmatch(r'(?:type|enter|append) (?:"(.*?)" (?:in|into) (.+)|(.+))', command, re.I | re.S)
        text = ""
        if click:
            control = resolve(click[2]) if click[2] else self.current
            if not control:
                raise ValueError("Choose a control first, for example Click Save.")
            point = click[1].lower() in ("point to", "move to") or control["method"] == "type"
        elif typing:
            text = typing[1] if typing[2] else typing[3]
            if text.startswith('"') and text.endswith('"'):
                text = text[1:-1]
            if not text or len(text) > 8000:
                raise ValueError("Type between 1 and 8,000 characters.")
            edits = [item for item in controls if item["method"] == "type"]
            control = resolve(typing[2]) if typing[2] else self.current
            if not control or control["method"] != "type":
                if typing[2] or len(edits) != 1:
                    raise ValueError('Choose a field with Type "hello" into Search.')
                control = edits[0]
            point = False
        else:
            return 'Try List controls, Point to Save, Click Save, or Type "hello" into Search.'
        if control not in controls:
            raise RuntimeError("Control changed. List controls again.")
        if stop.is_set():
            return "Cancelled."
        self.current = control
        label = describe(control)
        if point:
            return "Suna pointer on " + label
        details = f"Window: {self.window['title']}\nControl: {label}\n"
        details += f"Append text to the end:\n{text}" if typing else "Activate this control?"
        if not approve(details) or stop.is_set():
            return "Cancelled."
        bridge(self.window, stop, control, text)
        return ("Appended text to " if typing else "Activated ") + label

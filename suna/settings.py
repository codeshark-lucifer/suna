"""Local preferences for the GUI. CLI callers keep their own approval flow."""
import json
from .config import DATA

PATH = DATA / "settings.json"
POLICIES = ("Ask every time", "Always allow", "Block")
TOOLS = {
    "apps": "Launch Notepad, Calculator or Explorer",
    "workspace": "Access the workspace and open documents",
    "write": "Create or replace workspace files",
    "capture": "Capture the screen for desktop tasks",
    "actions": "Control mouse, keyboard and browser",
}
OPTIONS = {
    **dict.fromkeys(TOOLS, POLICIES),
    "mode": ("Agent", "Chat", "Files", "Desktop", "Background"),
    "engine": ("Environment", "auto", "tinyasr", "whisper"),
    "language": ("Environment", "en", "km"),
}
DEFAULTS = {key: choices[0] for key, choices in OPTIONS.items()} | {"speak": False}


def load(path=PATH):
    try:
        raw = json.loads(path.read_text(encoding="utf8"))
    except (OSError, ValueError):
        return DEFAULTS.copy()
    if not isinstance(raw, dict):
        return DEFAULTS.copy()
    result = DEFAULTS.copy()
    for key, choices in OPTIONS.items():
        if raw.get(key) in choices:
            result[key] = raw[key]
    result["speak"] = raw.get("speak") is True
    return result


def save(values, path=PATH):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(values, indent=2), encoding="utf8")
    temp.replace(path)


def allowed(values, key, prompt, ask, stop):
    if stop.is_set():
        return False
    choice = values.get(key, POLICIES[0])
    if choice == "Block":
        raise PermissionError(f"Blocked in Settings: {TOOLS[key]}")
    return (choice == "Always allow" or ask(prompt)) and not stop.is_set()

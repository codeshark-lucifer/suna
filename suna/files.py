"""All file tools operate on relative names inside the selected folder."""
import os
import tempfile
from pathlib import Path, PureWindowsPath

LIMIT = 32000


def resolve(root, name):
    path = PureWindowsPath(name)
    if path.anchor or ".." in path.parts or ":" in name:
        raise ValueError("Use a relative path inside the workspace.")
    target = root.resolve()
    for part in path.parts:
        if part.endswith((" ", ".")) or getattr(os.path, "isreserved", lambda x: False)(part):
            raise ValueError("Invalid Windows filename.")
        target /= part
        if target.is_symlink() or getattr(target, "is_junction", lambda: False)():
            raise ValueError("Links and junctions are disabled.")
    if not target.resolve().is_relative_to(root.resolve()):
        raise ValueError("Outside workspace.")
    return target


def execute(root, action, approve):
    kind = action["action"]
    path = resolve(root, action.get("path", "."))
    if kind == "list":
        with os.scandir(path) as items:
            names = []
            for entry in items:
                if len(names) == 200:
                    names.append("[more entries omitted]")
                    break
                names.append(entry.name + ("/" if entry.is_dir(follow_symlinks=False) else ""))
        return "\n".join(sorted(names)) or "(empty)"
    if kind == "read":
        with path.open(encoding="utf-8-sig") as stream:
            data = stream.read(LIMIT + 1)
        return data[:LIMIT] + ("\n[truncated]" if len(data) > LIMIT else "")
    if kind != "write" or not action.get("path"):
        raise ValueError("Expected list, read or write with a file path.")
    content = action["content"]
    if not isinstance(content, str) or len(content) > LIMIT or "\0" in content:
        raise ValueError("Expected up to 32000 characters of text.")
    exists = path.exists()
    if exists and (not path.is_file() or path.stat().st_size > LIMIT * 4):
        raise ValueError("Only small text files can be replaced.")
    original = path.read_bytes() if exists else None
    if exists:
        original.decode("utf-8-sig")
    label = "Replace entire file" if exists else "Create file"
    if not approve(f"{label}\n{path}\n\n{content}"):
        raise PermissionError("Write cancelled.")
    if resolve(root, action["path"]) != path or (path.read_bytes() if path.exists() else None) != original:
        raise ValueError("File changed during review.")
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        staging = Path(temp.name)
        try:
            temp.write(content.encode("utf-8"))
            temp.close()
            staging.replace(path) if exists else staging.rename(path)
        finally:
            temp.close()
            staging.unlink(missing_ok=True)
    return f"Saved {path.relative_to(root)} ({len(content)} characters)."

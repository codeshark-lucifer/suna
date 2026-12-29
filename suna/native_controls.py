"""Standard Windows controls for applications that lack UI Automation patterns."""
import ctypes as c
from ctypes import wintypes as win
import re


def send(hwnd, message, param=0, data=0):
    result = c.c_size_t()
    if not c.windll.user32.SendMessageTimeoutW(win.HWND(hwnd), message, win.WPARAM(param),
                                              win.LPARAM(data), 2, 1500, c.byref(result)):
        raise RuntimeError("Target is unavailable. Check the window before retrying.")
    return result.value


def controls(window):
    user = c.windll.user32
    root = win.HWND(window["hwnd"])
    result = []
    title = c.create_unicode_buffer(1024)
    user.GetWindowTextW(root, title, 1024)
    if title.value != window["title"]:
        raise RuntimeError("Window changed. Select it again.")

    @c.WINFUNCTYPE(win.BOOL, win.HWND, win.LPARAM)
    def visit(handle, _):
        hwnd = win.HWND(handle)
        pid = win.DWORD()
        user.GetWindowThreadProcessId(hwnd, c.byref(pid))
        if pid.value != window["pid"] or not user.IsWindowVisible(hwnd) or not user.IsWindowEnabled(hwnd):
            return True
        name = c.create_unicode_buffer(256)
        user.GetClassNameW(hwnd, name, 256)
        match = re.fullmatch(r"(?:WindowsForms\d+\.)?(Edit|RichEdit\w*|Button)(?:\.app\..*)?",
                             name.value, re.I)
        if not match:
            return True
        style = user.GetWindowLongW(hwnd, -16)
        if match[1].lower() == "button":
            if style & 15 == 7:
                return True
            kind, method = "Button", "click"
            label = c.create_unicode_buffer(512)
            try:
                send(handle, 0x000D, 512, c.addressof(label))
            except RuntimeError:
                return True
            text = label.value.replace("&", "") or kind
        else:
            if style & (0x20 | 0x800):  # ES_PASSWORD or ES_READONLY
                return True
            kind, method, text = "Edit", "type", "Edit"
        result.append(dict(native=handle, id=str(handle), label=text, kind=kind, method=method))
        return len(result) < 150

    user.EnumChildWindows(root, visit, 0)
    return result


def apply(window, control, text, stop):
    if control not in controls(window) or stop.is_set():
        raise RuntimeError("Control changed or request cancelled.")
    handle = control["native"]
    if control["method"] == "click":
        send(handle, 0x00F5)  # BM_CLICK
        return
    before = send(handle, 0x000E)
    send(handle, 0x00B1, before, before)  # EM_SETSEL
    if stop.is_set():
        return
    value = c.create_unicode_buffer(text)
    send(handle, 0x00C2, 1, c.addressof(value))  # EM_REPLACESEL
    if send(handle, 0x000E) <= before:
        raise RuntimeError("The field did not accept text.")

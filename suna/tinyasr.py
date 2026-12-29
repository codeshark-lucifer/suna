"""TinyASR v10 streaming binding. Each listener owns one native session."""
import ctypes as c
import json

import numpy as np

from .config import ROOT

HOME = ROOT / "models" / "tinyasr"


def library(directory):
    lib = c.CDLL(str(directory / "tinyasr.dll"))
    ptr, string, size, uint = c.c_void_p, c.c_char_p, c.c_size_t, c.c_uint32

    def bind(name, result, *arguments):
        fn = getattr(lib, "tinyasr_" + name)
        fn.restype = result
        fn.argtypes = list(arguments)

    bind("version", uint)
    if lib.tinyasr_version() != 10:
        raise RuntimeError("Suna requires TinyASR C API v10.")
    bind("load_file", ptr, string, string, ptr, size)
    bind("free", None, ptr)
    bind("session_new", ptr, ptr, string, ptr, uint, c.c_int, ptr, size)
    bind("session_push", string, ptr, ptr, size)
    bind("session_free", None, ptr)
    return lib


class TinyASR:
    def __init__(self, language="en", directory=HOME):
        self.lib = library(directory)
        error = c.create_string_buffer(1024)
        self.model = self.lib.tinyasr_load_file(
            str(directory / "en-km.tzf").encode(), str(directory / "silero_vad.onnx").encode(),
            error, len(error))
        if not self.model:
            raise RuntimeError(error.value.decode(errors="replace") or "Model loading failed")
        self.session = self.lib.tinyasr_session_new(
            self.model, language.encode(), None, 4, 0, error, len(error))
        if not self.session:
            self.lib.tinyasr_free(self.model)
            raise RuntimeError(error.value.decode(errors="replace") or "Session creation failed")

    def push(self, frame):
        samples = np.ascontiguousarray(frame, dtype=np.float32)
        raw = self.lib.tinyasr_session_push(self.session, samples.ctypes.data, samples.size)
        if not raw:
            raise RuntimeError("TinyASR returned no event array")
        return json.loads(raw)

    def close(self):
        if self.session:
            self.lib.tinyasr_session_free(self.session)
            self.lib.tinyasr_free(self.model)
            self.session = self.model = None


def messages(events):
    """Only final words enter the agent. Never forward embedded protocol lines."""
    for event in events:
        kind = event["type"]
        if kind == "commit":
            words = event["words"]
        elif kind == "partial":
            words = event.get("open", []) + event.get("tail", [])
        else:
            continue
        text = " ".join(" ".join(w["text"] for w in words).split())
        if kind == "partial":
            yield "partial:" + text
        elif text:
            yield "text:" + text

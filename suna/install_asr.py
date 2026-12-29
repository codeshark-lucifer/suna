"""Fetch the upstream library and just the English/Khmer and VAD models."""
import gzip
import os
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
from .tinyasr import HOME, TinyASR


def install():
    HOME.mkdir(parents=True, exist_ok=True)
    source = HOME / "source"
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", CARGO_TARGET_DIR=str(HOME / "target"))

    def run(*args, cwd=source):
        subprocess.run(args, cwd=cwd, env=env, check=True, timeout=600)

    if not (source / ".git").exists():
        run("git", "clone", "--depth=1", "--filter=blob:none", "--no-checkout",
            "https://github.com/dkaraush/tinyasr.git", "source", cwd=HOME)
    run("git", "checkout", "HEAD", "--", "src", "include", "Cargo.toml", "LICENSE",
        "models/en-km.tzf.gz", "models/silero_vad.onnx.gz")
    stage = HOME / "build"
    stage.mkdir(exist_ok=True)
    manifest = (source / "Cargo.toml").read_text(encoding="utf8")
    if '"staticlib"' not in manifest:
        raise RuntimeError("Unexpected TinyASR library manifest")
    (stage / "Cargo.toml").write_text(manifest.replace('"staticlib"', '"cdylib"'), encoding="utf8")
    shutil.copytree(source / "src", stage / "src", dirs_exist_ok=True)
    shutil.copytree(source / "include", stage / "include", dirs_exist_ok=True)
    run("cargo", "build", "--release", "--offline", "--features", "c-api", cwd=stage)
    shutil.copyfile(HOME / "target/release/tinyasr.dll", stage / "tinyasr.dll")
    for name in ("en-km.tzf", "silero_vad.onnx"):
        with gzip.open(source / "models" / (name + ".gz")) as src, (stage / name).open("wb") as dst:
            shutil.copyfileobj(src, dst)
    for lang in ("en", "km"):
        engine = TinyASR(lang, stage)
        try:
            engine.push(np.zeros(16000, dtype=np.float32))
        finally:
            engine.close()
    for name in ("en-km.tzf", "silero_vad.onnx", "tinyasr.dll"):
        shutil.copyfile(stage / name, HOME / name)
    print("TinyASR loaded successfully for English and Khmer.")


if __name__ == "__main__":
    try:
        install()
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        sys.exit(f"TinyASR installation failed: {exc}")

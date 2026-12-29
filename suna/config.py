import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKSPACE = Path(os.getenv("SUNA_WORKSPACE", ROOT / "workspace")).expanduser().resolve()
DATA = ROOT / "data"
HOST = "http://127.0.0.1:" + str(int(os.getenv("SUNA_PORT", "11434")))
MODELS = {
    "Background": "Windows controls",
    "Agent": os.getenv("SUNA_ROUTER_MODEL", os.getenv("OLLAMA_MODEL", "qwen3:0.6b")),
    "Chat": os.getenv("OLLAMA_MODEL", "qwen3:0.6b"),
    "Files": os.getenv("SUNA_FILE_MODEL", "qwen3-vl:2b-instruct"),
    "Desktop": os.getenv("SUNA_VISION_MODEL", "qwen3-vl:2b-instruct"),
}

"""Local, offline microphone listener for the Suna UI."""
import os
import queue
import threading
from collections import deque
import numpy as np
import sounddevice as sd
from .tinyasr import TinyASR, messages

RATE = 16000
BLOCK = 1600  # 0.1 s
START_BLOCKS = 3      # loud blocks in a row before speech starts
END_SILENCE = 8       # quiet blocks that end an utterance
MAX_BLOCKS = 300      # longest utterance (30 s)
MODEL_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models", "whisper-tiny.en")
audio = queue.Queue(maxsize=100)
jobs = queue.Queue(maxsize=2)

def audio_callback(indata, frames, time_info, status):
    try: audio.put_nowait(indata[:, 0].copy())
    except queue.Full: print("error:audio buffer full", flush=True)

def transcribe_worker(model):
    while True:
        data = jobs.get()
        try:
            segments, _ = model.transcribe(data, language="en", beam_size=1, condition_on_previous_text=False, vad_filter=True)
            result = " ".join(s.text.strip() for s in segments).strip()
            if result: print("text:" + result.replace("\n", " "), flush=True)
        except Exception as exc:
            print("error:" + str(exc), flush=True)
def whisper():
    from faster_whisper import WhisperModel
    model = WhisperModel(MODEL_PATH, device="cpu", compute_type="int8", local_files_only=True)
    threading.Thread(target=transcribe_worker, args=(model,), daemon=True).start()
    threshold = float(os.getenv("SUNA_VOICE_THRESHOLD", "0.012"))
    pre = deque(maxlen=4); frames = []; hot = silence = 0
    with sd.InputStream(samplerate=RATE, blocksize=BLOCK, channels=1, dtype="float32", callback=audio_callback):
        print("ready:Whisper English", flush=True)
        while True:
            frame = audio.get()
            loud = float(np.sqrt(np.mean(frame * frame))) >= threshold
            if not frames:
                pre.append(frame)
                hot = hot + 1 if loud else 0
                if hot >= START_BLOCKS:
                    frames = list(pre)
                    pre.clear()
                    silence = 0
                    print("speech", flush=True)
            else:
                frames.append(frame)
                silence = 0 if loud else silence + 1
                if silence >= END_SILENCE or len(frames) >= MAX_BLOCKS:
                    if not jobs.full(): jobs.put_nowait(np.concatenate(frames))
                    else: print("error:transcription busy, please repeat", flush=True)
                    frames = []
                    pre.clear()
                    hot = 0

def stream(engine, language):
    speaking = False
    with sd.InputStream(samplerate=RATE, blocksize=BLOCK, channels=1,
                        dtype="float32", callback=audio_callback):
        print("ready:TinyASR " + language, flush=True)
        while True:
            for line in messages(engine.push(audio.get())):
                if line.startswith("partial:") and line != "partial:" and not speaking:
                    speaking = True
                    print("speech", flush=True)
                elif line.startswith("text:") or line == "partial:":
                    speaking = False
                print(line, flush=True)


def main():
    choice = os.getenv("SUNA_STT", "auto").lower()
    language = os.getenv("SUNA_LANGUAGE", "en").lower()
    if choice not in ("auto", "tinyasr", "whisper") or language not in ("en", "km"):
        raise ValueError("Use SUNA_STT=auto/tinyasr/whisper and SUNA_LANGUAGE=en/km")
    if choice != "whisper":
        try:
            engine = TinyASR(language)
        except (OSError, RuntimeError, AttributeError) as exc:
            if choice == "tinyasr" or language != "en":
                raise RuntimeError("TinyASR unavailable. Run python -m suna.install_asr") from exc
            print("error:TinyASR unavailable. Using English Whisper.", flush=True)
        else:
            try:
                return stream(engine, language)
            finally:
                engine.close()
    if language != "en":
        raise ValueError("Khmer requires TinyASR. Set SUNA_STT=auto.")
    whisper()


if __name__ == "__main__":
    main()

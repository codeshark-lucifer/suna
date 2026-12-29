import queue
import tkinter as tk
from threading import Event, Thread
from tkinter import messagebox, ttk
from tkinter.scrolledtext import ScrolledText

from . import agent, audio
from .config import MODELS, WORKSPACE
from .history import History


class App:
    def __init__(self, root):
        self.root = root
        self.history = History()
        self.events = queue.Queue()
        self.active = self.listener = self.dialog = self.speaker = None
        root.title("Suna  /  Local assistant")
        root.geometry("860x620")
        root.minsize(660, 440)
        root.option_add("*Font", "{Segoe UI} 10")
        frame = ttk.Frame(root, padding=16)
        frame.pack(fill="both", expand=True)
        bar = ttk.Frame(frame)
        bar.pack(fill="x")
        ttk.Label(bar, text="Suna", font=("Segoe UI", 20, "bold")).pack(side="left")
        self.mode = ttk.Combobox(bar, values=list(MODELS), state="readonly", width=10)
        self.mode.current(0)
        self.mode.pack(side="left", padx=16)
        self.mode.bind("<<ComboboxSelected>>", self.refresh)
        ttk.Button(bar, text="Clear history", command=self.clear).pack(side="right")
        self.speak = tk.BooleanVar(value=True)
        ttk.Checkbutton(bar, text="Speak replies", variable=self.speak).pack(side="right", padx=12)
        self.info = ttk.Label(frame, foreground="#466078", wraplength=620)
        self.info.pack(anchor="w", pady=8)
        self.log = ScrolledText(frame, wrap="word", state="disabled", relief="flat",
                                padx=16, pady=12, font=("Segoe UI", 11), height=8)
        self.log.tag_config("label", foreground="#08675b", font=("Segoe UI", 10, "bold"))
        self.log.pack(fill="both", expand=True)
        self.status = ttk.Label(frame, text="Ready", wraplength=620)
        self.status.pack(anchor="w", pady=8)
        row = ttk.Frame(frame)
        row.pack(fill="x")
        self.entry = ttk.Entry(row, font=("Segoe UI", 12))
        self.entry.pack(side="left", fill="x", expand=True)
        self.entry.bind("<Return>", self.send)
        ttk.Button(row, text="Send", command=self.send).pack(side="left", padx=5)
        self.mic = ttk.Button(row, text="Start voice", command=self.toggle)
        self.mic.pack(side="left")
        ttk.Button(row, text="Stop", command=self.stop).pack(side="left", padx=5)
        root.bind("<Escape>", self.stop)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.refresh()
        self.entry.focus_set()
        root.after(35, self.pump)

    def append(self, text, tag=""):
        self.log.configure(state="normal")
        self.log.insert("end", text, tag)
        self.log.configure(state="disabled")
        self.log.see("end")

    def refresh(self, event=None):
        self.stop()
        if self.listener:
            self.toggle()
        mode = self.mode.get()
        self.scope = mode + (str(WORKSPACE) if mode == "Files" else "")
        hint = {"Chat": "Conversation only", "Files": str(WORKSPACE),
                "Desktop": "Review each action before it runs. Hide private windows."}
        self.info.configure(text=f"{MODELS[mode]}   /   {hint[mode]}")
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")
        for item in self.history.recent(self.scope):
            self.append("You\n" if item["role"] == "user" else "Suna\n", "label")
            self.append(item["content"] + "\n\n")
        self.status.configure(text="Ready")

    def clear(self):
        if messagebox.askyesno("Clear history", "Delete saved conversations for this mode?"):
            self.history.clear(self.scope)
            self.refresh()

    def stop(self, event=None):
        if self.active:
            self.active.set()
            self.active = None
            if self.speaker:
                self.speaker.cancel()
            if self.dialog:
                self.dialog.destroy()
                self.dialog = None
            self.append("\n[Stopped]\n\n")
            self.status.configure(text="Stopped")

    def toggle(self):
        if self.listener:
            self.listener.terminate()
            self.listener = None
            self.mic.configure(text="Start voice")
            self.status.configure(text="Microphone off")
        else:
            self.listener = audio.listen(self.events)
            self.mic.configure(text="Stop voice")
            self.status.configure(text="Loading speech recognition…")

    def send(self, event=None):
        text = self.entry.get().strip()
        self.entry.delete(0, "end")
        if text:
            self.submit(text)

    def submit(self, text):
        self.stop()
        self.active = token = Event()
        self.question, self.answer = text, ""
        self.append("You\n", "label")
        self.append(text + "\n\n")
        self.append("Suna\n", "label")
        self.status.configure(text="Thinking…")
        mode = self.mode.get()
        past = self.history.recent(self.scope)

        def post(kind, value):
            self.events.put((token, kind, value))

        def approve(description):
            result = queue.Queue()
            post("approve", (description, result))
            while not token.is_set():
                try:
                    return result.get(timeout=0.1)
                except queue.Empty:
                    continue
            return False

        speaker = audio.Speaker(token, lambda msg: post("warning", msg)) if self.speak.get() else None
        self.speaker = speaker

        def work():
            try:
                if mode == "Files":
                    WORKSPACE.mkdir(parents=True, exist_ok=True)
                for chunk in agent.run(mode, text, past, WORKSPACE, token, approve,
                                       lambda msg: post("status", msg)):
                    if token.is_set():
                        return
                    post("text", chunk)
                    if speaker:
                        speaker.feed(chunk)
                if speaker:
                    speaker.finish()
                post("done", "")
            except Exception as exc:
                if speaker:
                    speaker.cancel()
                post("error", str(exc))

        Thread(target=work, daemon=True).start()

    def review(self, description, result):
        self.dialog = window = tk.Toplevel(self.root)
        window.title("Suna  /  Review request")
        window.geometry("650x420")
        window.transient(self.root)
        window.grab_set()

        def decide(value):
            window.destroy()
            self.dialog = None
            result.put(value)

        window.protocol("WM_DELETE_WINDOW", lambda: decide(False))
        window.bind("<Escape>", lambda e: decide(False))
        bar = ttk.Frame(window, padding=10)
        bar.pack(side="bottom", fill="x")
        ttk.Button(bar, text="Decline", command=lambda: decide(False)).pack(side="right")
        ttk.Button(bar, text="Allow once", command=lambda: decide(True)).pack(side="right", padx=8)
        body = ScrolledText(window, wrap="word", padx=10, pady=10)
        body.pack(fill="both", expand=True)
        body.insert("end", description)
        body.configure(state="disabled")
        window.lift()
        window.focus_force()

    def handle(self, source, kind, value):
        if source is self.listener:
            if kind == "closed":
                self.toggle()
                self.append(f"Voice stopped. {value}\n")
            elif value.startswith("ready:"):
                self.voice_label = "Voice ready · " + value[6:]
                self.status.configure(text=self.voice_label)
                self.mic.configure(text="Stop " + value[6:].split()[0])
            elif value.startswith("partial:"):
                self.status.configure(text=value[8:][-110:] or self.voice_label)
            elif value.startswith("error:"):
                self.append(value[6:] + "\n")
            elif value == "speech":
                self.stop()
            elif value.startswith("text:"):
                self.submit(value[5:])
            else:
                self.status.configure(text="Voice ready" if value == "ready" else value)
        elif source is self.active:
            if kind == "approve":
                self.review(*value)
            elif kind == "text":
                self.answer += value
                self.append(value)
            elif kind == "status":
                self.status.configure(text=value)
            elif kind == "warning":
                self.append(f"\n[{value}]\n")
            elif kind in ("error", "done"):
                self.active = None
                self.status.configure(text="Ready")
                if kind == "error":
                    self.append(f"\n[Stopped] {value}")
                elif self.answer:
                    self.history.save(self.scope, self.question, self.answer)
                else:
                    self.append("[Model returned an empty reply]")
                self.append("\n\n")

    def pump(self):
        try:
            for _ in range(150):
                self.handle(*self.events.get_nowait())
        except queue.Empty:
            pass
        finally:
            self.root.after(35, self.pump)

    def close(self):
        self.stop()
        if self.listener:
            self.toggle()
        self.history.db.close()
        self.root.destroy()


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()

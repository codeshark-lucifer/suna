import queue
import tkinter as tk
from threading import Event, Thread
from tkinter import messagebox, ttk
from tkinter.scrolledtext import ScrolledText

from PIL import ImageTk
from . import agent, audio, background, settings, screen, tools
from .preferences import Preferences
from .config import MODELS, WORKSPACE
from .history import History


class App:
    def __init__(self, root):
        self.root = root
        self.history = History()
        self.preferences = settings.load()
        self.events = queue.Queue()
        self.active = self.listener = self.dialog = self.speaker = None
        self.feed = self.last_image = None
        self.pointer = None
        root.title("Suna  /  Local assistant")
        root.geometry("860x620")
        root.minsize(660, 440)
        root.option_add("*Font", "{Segoe UI} 10")
        frame = ttk.Frame(root, padding=16)
        frame.pack(fill="both", expand=True)
        bar = ttk.Frame(frame)
        bar.pack(fill="x")
        ttk.Label(bar, text="Suna", font=("Segoe UI", 20, "bold")).pack(side="left")
        self.mode = ttk.Combobox(bar, values=list(MODELS), state="readonly", width=13)
        self.mode.set(self.preferences["mode"])
        self.mode.pack(side="left", padx=16)
        self.mode.bind("<<ComboboxSelected>>", self.refresh)
        ttk.Button(bar, text="Clear history", command=self.clear).pack(side="right")
        ttk.Button(bar, text="Settings", command=self.open_settings).pack(side="right", padx=6)
        self.speak = tk.BooleanVar(value=self.preferences["speak"])
        ttk.Checkbutton(bar, text="Speak replies", variable=self.speak,
                        command=self.save_speech).pack(side="right", padx=6)
        self.info = ttk.Label(frame, foreground="#466078", wraplength=620)
        self.info.pack(anchor="w", pady=8)
        sharing = ttk.Frame(frame)
        sharing.pack(fill="x", pady=(0, 6))
        self.share = ttk.Button(sharing, text="Share screen", command=self.toggle_screen)
        self.share.pack(side="left")
        self.live = ttk.Label(sharing, foreground="#ab301c")
        self.live.pack(side="left", padx=8)
        self.clock = ttk.Label(sharing, foreground="#466078")
        self.clock.pack(side="right")
        self.targets = ttk.Frame(frame)
        ttk.Label(self.targets, text="Target window").pack(side="left")
        self.target = ttk.Combobox(self.targets, state="readonly")
        self.target.pack(side="left", expand=True, fill="x", padx=8)
        self.target.bind("<<ComboboxSelected>>", self.select_window)
        ttk.Button(self.targets, text="Refresh windows", command=self.list_windows).pack(side="right")
        self.panel = ttk.Frame(frame)
        self.thumb = ttk.Label(self.panel, cursor="crosshair")
        self.thumb.pack(side="left")
        self.thumb.bind("<Button-1>", self.focus_region)
        ttk.Label(self.panel, text="Click the preview to focus on small text.\nDesktop actions always use the full display.").pack(anchor="w", padx=12)
        ttk.Button(self.panel, text="Full display", command=self.reset_region).pack(anchor="w", padx=12)
        self.read_only = tk.BooleanVar(value=False)
        ttk.Checkbutton(self.panel, text="Ask about screen only (no actions)",
                        variable=self.read_only).pack(anchor="w", padx=12)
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
        ttk.Button(row, text="Stop", command=self.stop_all).pack(side="left", padx=5)
        root.bind("<Escape>", self.stop_all)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.refresh()
        self.entry.focus_set()
        root.after(35, self.pump)
        self.tick()

    def tick(self):
        self.clock.configure(text=tools.local_clock())
        self.root.after(1000, self.tick)

    def stop_all(self, event=None):
        self.stop()
        if self.feed:
            self.feed.close()
            self.feed = self.last_image = None
            self.thumb.configure(image="")
            self.thumb.photo = None
            self.panel.pack_forget()
            self.live.configure(text="")
            self.share.configure(text="Share screen")
            self.read_only.set(False)

    def toggle_screen(self):
        if self.feed:
            self.stop_all()
            return
        if self.preferences["capture"] == "Block":
            messagebox.showinfo("Screen", "Screen capture is blocked in Settings.")
            return
        if self.active:
            self.status.configure(text="Finish or stop the current request before sharing.")
            return
        if not messagebox.askyesno("Share primary display",
                "Continuously capture your primary display until stopped? Hide private windows. "
                "Suna keeps recent frames in memory and sends selected frames to local Ollama "
                "for screen questions and desktop tasks. Answers are saved in history."):
            return
        self.feed = screen.Feed().start()
        self.share.configure(text="Stop sharing")
        self.live.configure(text="LIVE · Primary display")
        self.panel.pack(before=self.log, fill="x", pady=(0, 6))
        self.update_preview(self.feed)

    def update_preview(self, feed):
        if self.feed is not feed:
            return
        if feed.error:
            self.stop_all()
            self.status.configure(text=feed.error)
            return
        frame = feed.latest
        if frame and frame[1] is not self.last_image:
            self.last_image = frame[1]
            self.thumb.photo = ImageTk.PhotoImage(screen.preview(frame[1]))
            self.thumb.configure(image=self.thumb.photo)
        self.root.after(250, self.update_preview, feed)

    def focus_region(self, event):
        if self.feed and self.last_image:
            self.feed.focus = (event.x / self.thumb.winfo_width(), event.y / self.thumb.winfo_height())
            self.live.configure(text="LIVE · Focused 2×")

    def reset_region(self):
        if self.feed:
            self.feed.focus = None
            self.live.configure(text="LIVE · Primary display")

    def append(self, text, tag=""):
        self.log.configure(state="normal")
        self.log.insert("end", text, tag)
        self.log.configure(state="disabled")
        self.log.see("end")

    def list_windows(self):
        self.stop()
        self.pointer = None
        self.windows = background.windows()
        self.target.configure(values=[f"{i}. {w['title']}" for i, w in enumerate(self.windows, 1)])
        self.target.set("")
        self.status.configure(text="Select a window, then ask to list controls.")

    def select_window(self, event=None):
        self.stop()
        index = self.target.current()
        if index >= 0:
            self.pointer = background.Pointer(self.windows[index])
            self.status.configure(text="Ready · List controls, Click Save, or Type hello")

    def refresh(self, event=None):
        self.stop_all()
        if self.listener:
            self.toggle()
        mode = self.mode.get()
        self.targets.pack_forget()
        self.pointer = None
        if mode == "Background":
            self.targets.pack(before=self.log, fill="x", pady=(0, 8))
            self.list_windows()
        self.share.configure(state="normal" if mode in ("Agent", "Desktop") else "disabled")
        self.scope = mode + (str(WORKSPACE) if mode in ("Agent", "Files") else "")
        hint = {"Agent": "Apps, files, desktop and chat · Try “Open Notepad”",
                "Background": "Independent pointer · Select a window and try “List controls”",
                "Chat": "Conversation only", "Files": str(WORKSPACE),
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

    def save_speech(self):
        self.preferences["speak"] = self.speak.get()
        try:
            settings.save(self.preferences)
        except OSError as exc:
            messagebox.showerror("Could not save settings", str(exc))

    def open_settings(self):
        if self.active:
            if not messagebox.askyesno("Settings", "Stop the current request to change settings?"):
                return
            self.stop()
        self.stop_all()
        if self.listener:
            self.toggle()

        def apply(values):
            self.preferences = values
            self.speak.set(values["speak"])
            self.status.configure(text="Settings saved. Startup mode applies next launch.")

        Preferences(self.root, self.preferences, apply)

    def toggle(self):
        if self.listener:
            self.listener.terminate()
            self.listener = None
            self.mic.configure(text="Start voice")
            self.status.configure(text="Microphone off")
        else:
            self.listener = audio.listen(self.events, self.preferences)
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
        preferences = self.preferences.copy()
        feed = self.feed
        screen_only = self.read_only.get()
        pointer = self.pointer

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
                for chunk in agent.run(mode, text, past, WORKSPACE, token, approve,
                                       lambda msg: post("status", msg), preferences=preferences,
                                       feed=feed, screen_only=screen_only, pointer=pointer):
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
        self.stop_all()
        if self.listener:
            self.toggle()
        self.history.db.close()
        self.root.destroy()


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()

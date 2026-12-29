import tkinter as tk
from tkinter import messagebox, ttk

from . import settings
from .config import WORKSPACE


class Preferences(tk.Toplevel):
    def __init__(self, parent, current, apply):
        super().__init__(parent)
        self.original = current
        self.apply = apply
        self.title("Suna settings")
        self.transient(parent)
        self.resizable(False, False)
        self.bind("<Escape>", lambda event: self.destroy())
        self.fields = {}
        body = ttk.Frame(self, padding=18)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="Settings", font=("Segoe UI", 17, "bold")).pack(anchor="w")
        tabs = ttk.Notebook(body)
        tabs.pack(fill="both", expand=True, pady=12)
        tools = ttk.Frame(tabs, padding=14)
        general = ttk.Frame(tabs, padding=14)
        tabs.add(tools, text="  Agent permissions  ")
        tabs.add(general, text="  Startup & voice  ")

        def row(frame, key, title):
            line = ttk.Frame(frame)
            line.pack(fill="x", pady=5)
            var = self.fields[key] = tk.StringVar(self, value=current[key])
            ttk.Combobox(line, textvariable=var, values=settings.OPTIONS[key],
                         width=17, state="readonly").pack(side="right")
            ttk.Label(line, text=title).pack(side="left", padx=(0, 18))

        for key, label in settings.TOOLS.items():
            row(tools, key, label)
        ttk.Separator(tools).pack(fill="x", pady=10)
        ttk.Label(tools, text=f"Workspace   {WORKSPACE}", wraplength=480).pack(anchor="w")
        ttk.Label(tools, wraplength=480, foreground="#96400d",
                  text="Always allow skips review for typed and spoken requests, even after restart. "
                       "Desktop control can affect other apps and files outside the workspace.").pack(anchor="w", pady=6)
        row(general, "mode", "Mode on startup")
        row(general, "engine", "Speech engine")
        row(general, "language", "Recognition language")
        self.fields["speak"] = tk.BooleanVar(self, value=current["speak"])
        ttk.Checkbutton(general, text="Speak replies", variable=self.fields["speak"]).pack(anchor="w", pady=10)
        ttk.Label(general, wraplength=460, text="Environment uses your launch configuration. "
                  "Auto prefers TinyASR. English (en) supports Whisper fallback. "
                  "Khmer (km) requires TinyASR.").pack(anchor="w")
        footer = ttk.Frame(body)
        footer.pack(fill="x")
        ttk.Button(footer, text="Reset defaults", command=self.reset).pack(side="left")
        ttk.Button(footer, text="Save", command=self.commit).pack(side="right")
        ttk.Button(footer, text="Cancel", command=self.destroy).pack(side="right", padx=6)
        self.grab_set()
        self.focus_set()

    def reset(self):
        for key, value in settings.DEFAULTS.items():
            self.fields[key].set(value)

    def commit(self):
        values = {k: var.get() for k, var in self.fields.items()}
        if values["engine"] == "whisper" and values["language"] == "km":
            messagebox.showerror("Voice", "Select auto or tinyasr for Khmer.", parent=self)
            return
        granted = [label for key, label in settings.TOOLS.items()
                   if values[key] == "Always allow" and values[key] != self.original[key]]
        if granted and not messagebox.askyesno(
                "Confirm automatic access", "Skip future approval for these tools?\n\n" +
                "\n".join(granted) + "\n\nThis includes voice requests and persists after restart.",
                default="no", parent=self):
            return
        try:
            settings.save(values)
        except OSError as exc:
            messagebox.showerror("Could not save settings", str(exc), parent=self)
            return
        self.apply(values)
        self.destroy()

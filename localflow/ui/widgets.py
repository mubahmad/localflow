"""Reusable UI widgets for LocalFlow settings.

- HotkeyCapture: a button that records the next key combo via the keyboard lib.
- VUMeter: a small animated input-level bar.
- LabeledControl: label + arbitrary control row helper.
"""

import logging

import customtkinter as ctk

logger = logging.getLogger("localflow.ui.widgets")


def section_title(master, text):
    ctk.CTkLabel(master, text=text, font=("Segoe UI", 15, "bold"),
                 anchor="w").pack(fill="x", pady=(14, 4), padx=4)


def bound_switch(master, cfg, section, key, label, on_change=None):
    var = ctk.BooleanVar(value=bool(cfg.get(section, {}).get(key, False)))

    def _cb():
        cfg.setdefault(section, {})[key] = bool(var.get())
        if on_change:
            on_change()

    sw = ctk.CTkSwitch(master, text=label, variable=var, command=_cb)
    sw.pack(fill="x", padx=8, pady=4)
    return var


def bound_entry(master, cfg, section, key, label, cast=str, width=200,
                on_change=None):
    row = ctk.CTkFrame(master, fg_color="transparent")
    row.pack(fill="x", padx=8, pady=4)
    ctk.CTkLabel(row, text=label, width=180, anchor="w").pack(side="left")
    var = ctk.StringVar(value=str(cfg.get(section, {}).get(key, "")))

    def _cb(*_):
        raw = var.get()
        try:
            cfg.setdefault(section, {})[key] = cast(raw) if raw != "" else None
        except Exception:
            pass
        if on_change:
            on_change()

    ent = ctk.CTkEntry(row, textvariable=var, width=width)
    ent.pack(side="left")
    var.trace_add("write", _cb)
    return var


def bound_option(master, cfg, section, key, label, values, on_change=None):
    row = ctk.CTkFrame(master, fg_color="transparent")
    row.pack(fill="x", padx=8, pady=4)
    ctk.CTkLabel(row, text=label, width=180, anchor="w").pack(side="left")
    var = ctk.StringVar(value=str(cfg.get(section, {}).get(key, values[0])))

    def _cb(choice):
        cfg.setdefault(section, {})[key] = choice
        if on_change:
            on_change()

    opt = ctk.CTkOptionMenu(row, variable=var, values=[str(v) for v in values],
                            command=_cb)
    opt.pack(side="left")
    return var


class LabeledControl(ctk.CTkFrame):
    def __init__(self, master, label, control_factory, hint=None):
        super().__init__(master, fg_color="transparent")
        self.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(self, text=label, anchor="w").grid(
            row=0, column=0, sticky="w", padx=(0, 12), pady=4)
        self.control = control_factory(self)
        self.control.grid(row=0, column=1, sticky="ew", pady=4)
        if hint:
            ctk.CTkLabel(self, text=hint, anchor="w", text_color="gray",
                         font=("Segoe UI", 10)).grid(
                row=1, column=1, sticky="w")


class HotkeyCapture(ctk.CTkFrame):
    """Records the next pressed combo using the keyboard library."""

    def __init__(self, master, initial="", on_change=None):
        super().__init__(master, fg_color="transparent")
        self._value = initial
        self._on_change = on_change
        self._hook = None

        self.var = ctk.StringVar(value=initial or "(none)")
        self.entry = ctk.CTkEntry(self, textvariable=self.var, state="readonly",
                                  width=180)
        self.entry.grid(row=0, column=0, padx=(0, 8))
        self.btn = ctk.CTkButton(self, text="Press keys…", width=110,
                                 command=self._begin_capture)
        self.btn.grid(row=0, column=1)

    @property
    def value(self):
        return self._value

    def _begin_capture(self):
        import keyboard
        self.btn.configure(text="Listening…", state="disabled")
        try:
            # Blocks in a worker-free way: keyboard.read_hotkey waits for combo.
            import threading

            def _capture():
                try:
                    combo = keyboard.read_hotkey(suppress=False)
                except Exception as exc:
                    logger.warning("Hotkey capture failed: %s", exc)
                    combo = self._value
                self.after(0, self._finish_capture, combo)

            threading.Thread(target=_capture, daemon=True).start()
        except Exception as exc:
            logger.error("Capture error: %s", exc)
            self._finish_capture(self._value)

    def _finish_capture(self, combo):
        self._value = combo
        self.var.set(combo or "(none)")
        self.btn.configure(text="Press keys…", state="normal")
        if self._on_change:
            self._on_change(combo)


class VUMeter(__import__("tkinter").Frame):
    """Animated horizontal level bar driven by a level provider callable.

    Uses a plain tk.Frame/Canvas (not CTkFrame) so the raw canvas parents
    correctly inside customtkinter containers.
    """

    def __init__(self, master, level_provider=None, width=240, height=18):
        import tkinter as tk
        super().__init__(master, bg="#2b2b2b")
        self._provider = level_provider
        self._width, self._height = width, height
        self.canvas = tk.Canvas(self, width=width, height=height,
                                highlightthickness=0, bg="#2b2b2b")
        self.canvas.pack()
        self._running = False

    def set_provider(self, provider):
        self._provider = provider

    def start(self):
        self._running = True
        self._tick()

    def stop(self):
        self._running = False

    def _tick(self):
        # Stop quietly if the widget was destroyed (e.g. wizard moved on).
        if not self._running or not self.winfo_exists():
            return
        level = 0.0
        if self._provider:
            try:
                level = min(1.0, self._provider() * 8.0)
            except Exception:
                level = 0.0
        try:
            self.canvas.delete("all")
            n = 24
            for i in range(n):
                active = (i / n) < level
                color = "#3B82F6" if active else "#3a3a3a"
                x = 2 + i * (self._width - 4) / n
                self.canvas.create_rectangle(x, 2, x + (self._width - 4) / n - 2,
                                             self._height - 2, fill=color, outline="")
            self.after(60, self._tick)
        except Exception:
            self._running = False

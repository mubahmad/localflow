"""Status overlay for LocalFlow (v2).

A borderless, rounded, always-on-top, non-focus-stealing pill. It must never
become the foreground window, or paste would target the overlay instead of the
user's app: we apply WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW via ctypes.

Lives as a tk.Toplevel under the single shared hidden root (passed in). All
cross-thread updates go through ``root.after(...)``.

States: hidden (idle) | Recording (red dot + live VU meter + timer) |
Transcribing (spinner) | Error (amber flash) | Result preview (ghost toast).
"""

import ctypes
import ctypes.wintypes
import logging
import time
import tkinter as tk

logger = logging.getLogger("localflow.overlay")

GWL_EXSTYLE = -20
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOOLWINDOW = 0x00000080

_THEMES = {
    "dark": {"bg": "#1e1e1e", "fg": "#e0e0e0", "sub": "#9aa0a6"},
    "light": {"bg": "#f3f3f3", "fg": "#1a1a1a", "sub": "#5f6368"},
}


def _resolve_theme(name: str) -> dict:
    if name == "light":
        return _THEMES["light"]
    if name == "dark":
        return _THEMES["dark"]
    # system
    try:
        import darkdetect
        return _THEMES["light"] if darkdetect.theme() == "Light" else _THEMES["dark"]
    except Exception:
        return _THEMES["dark"]


class StatusOverlay:
    def __init__(self, cfg: dict, root: tk.Tk):
        self.cfg = cfg
        self.root = root
        ui = cfg.get("ui", {})
        self.enabled = ui.get("show_overlay", True)
        self.position = ui.get("overlay_position", "bottom_center")
        self.vu_enabled = ui.get("vu_meter", True)
        self.accent = ui.get("accent_color", "#3B82F6")
        self.theme = _resolve_theme(ui.get("theme", "system"))

        self.win = tk.Toplevel(root)
        self.win.withdraw()
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        try:
            self.win.attributes("-alpha", 0.95)
        except Exception:
            pass
        self.win.configure(bg=self.theme["bg"])

        self.canvas = tk.Canvas(
            self.win, width=240, height=46, bg=self.theme["bg"],
            highlightthickness=0,
        )
        self.canvas.pack()

        self._level_provider = None
        self._anim_job = None
        self._hide_job = None
        self._rec_start = 0.0
        self._spinner_phase = 0
        self._mode = "idle"
        self._dragging = False
        self._drag_offset = (0, 0)

        self.canvas.bind("<Button-1>", self._on_drag_start)
        self.canvas.bind("<B1-Motion>", self._on_drag_move)
        self.canvas.bind("<ButtonRelease-1>", self._on_drag_end)

        self.win.after(50, self._apply_noactivate_style)

    # ---- window style ----

    def _apply_noactivate_style(self):
        try:
            hwnd = ctypes.windll.user32.GetParent(self.win.winfo_id())
            if not hwnd:
                hwnd = self.win.winfo_id()
            ex = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            ex |= WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW
            ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, ex)
        except Exception as exc:
            logger.warning("Could not apply no-activate style: %s", exc)

    def apply_config(self, cfg: dict):
        """Re-read theme/position/vu from config (called on reload)."""
        self.cfg = cfg
        ui = cfg.get("ui", {})
        self.enabled = ui.get("show_overlay", True)
        self.position = ui.get("overlay_position", "bottom_center")
        self.vu_enabled = ui.get("vu_meter", True)
        self.accent = ui.get("accent_color", "#3B82F6")
        self.theme = _resolve_theme(ui.get("theme", "system"))
        self.win.configure(bg=self.theme["bg"])
        self.canvas.configure(bg=self.theme["bg"])

    # ---- positioning + dragging ----

    def _position_window(self):
        self.win.update_idletasks()
        w = self.win.winfo_width()
        h = self.win.winfo_height()
        sw = self.win.winfo_screenwidth()
        sh = self.win.winfo_screenheight()
        pos = self.position
        if pos == "custom":
            xy = self.cfg.get("ui", {}).get("overlay_custom_xy", [0, 0])
            x, y = int(xy[0]), int(xy[1])
        elif pos == "bottom_right":
            x, y = sw - w - 30, sh - h - 60
        elif pos == "cursor":
            try:
                pt = ctypes.wintypes.POINT()
                ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
                x, y = pt.x + 15, pt.y + 15
            except Exception:
                x, y = (sw - w) // 2, sh - h - 80
        else:
            x, y = (sw - w) // 2, sh - h - 80
        self.win.geometry(f"+{x}+{y}")

    def _on_drag_start(self, event):
        self._dragging = True
        self._drag_offset = (event.x, event.y)

    def _on_drag_move(self, event):
        if not self._dragging:
            return
        x = self.win.winfo_pointerx() - self._drag_offset[0]
        y = self.win.winfo_pointery() - self._drag_offset[1]
        self.win.geometry(f"+{x}+{y}")

    def _on_drag_end(self, event):
        self._dragging = False
        x, y = self.win.winfo_x(), self.win.winfo_y()
        self.cfg.setdefault("ui", {})["overlay_position"] = "custom"
        self.cfg["ui"]["overlay_custom_xy"] = [x, y]
        self.position = "custom"
        # Persist the dragged position.
        try:
            from .config import save_config
            save_config(self.cfg)
        except Exception:
            pass

    # ---- public API (any thread) ----

    def show_recording(self, level_provider=None):
        if not self.enabled:
            return
        self._level_provider = level_provider
        self.root.after(0, self._begin_recording)

    def show_transcribing(self):
        if not self.enabled:
            return
        self.root.after(0, self._begin_transcribing)

    def show_loading(self):
        self.show_state("Loading model…", auto_hide_ms=0)

    def show_error(self, message: str = "error"):
        self.show_state(f"⚠ {message}", color="#ffb84d", auto_hide_ms=2500)

    def show_result_preview(self, text: str):
        preview = (text[:60] + "…") if len(text) > 60 else text
        self.show_state(f"✓ {preview}", color=self.theme["sub"], auto_hide_ms=2000)

    def show_state(self, text: str, color=None, auto_hide_ms: int = 0):
        if not self.enabled:
            return
        self.root.after(0, self._draw_text, text, color, auto_hide_ms)

    def hide(self):
        self.root.after(0, self._hide)

    # ---- internal (main thread only) ----

    def _cancel_jobs(self):
        for attr in ("_anim_job", "_hide_job"):
            job = getattr(self, attr)
            if job is not None:
                try:
                    self.win.after_cancel(job)
                except Exception:
                    pass
                setattr(self, attr, None)

    def _begin_recording(self):
        self._cancel_jobs()
        self._mode = "recording"
        self._rec_start = time.time()
        self.win.deiconify()
        self._position_window()
        self._tick_recording()

    def _tick_recording(self):
        if self._mode != "recording":
            return
        c = self.canvas
        c.delete("all")
        th = self.theme
        elapsed = time.time() - self._rec_start
        # Red dot.
        c.create_oval(14, 18, 28, 32, fill="#ff5c5c", outline="")
        c.create_text(40, 25, anchor="w", text="Recording", fill=th["fg"],
                      font=("Segoe UI", 11, "bold"))
        # Timer.
        c.create_text(228, 25, anchor="e",
                      text=f"{int(elapsed)//60:02d}:{int(elapsed)%60:02d}",
                      fill=th["sub"], font=("Segoe UI", 10))
        # VU meter bars.
        if self.vu_enabled and self._level_provider:
            try:
                level = min(1.0, self._level_provider() * 8.0)
            except Exception:
                level = 0.0
            bars = 12
            for i in range(bars):
                bx = 118 + i * 8
                active = (i / bars) < level
                color = self.accent if active else th["bg"]
                outline = th["sub"]
                h = 4 + int((i / bars) * 16)
                c.create_rectangle(bx, 33 - h, bx + 5, 33,
                                   fill=color, outline=outline)
        self._anim_job = self.win.after(60, self._tick_recording)

    def _begin_transcribing(self):
        self._cancel_jobs()
        self._mode = "transcribing"
        self.win.deiconify()
        self._position_window()
        self._tick_spinner()

    def _tick_spinner(self):
        if self._mode != "transcribing":
            return
        c = self.canvas
        c.delete("all")
        th = self.theme
        self._spinner_phase = (self._spinner_phase + 1) % 8
        cx, cy, r = 24, 25, 9
        import math
        for i in range(8):
            ang = math.radians(i * 45)
            x = cx + r * math.cos(ang)
            y = cy + r * math.sin(ang)
            shade = (i + self._spinner_phase) % 8 / 8.0
            col = self.accent if shade > 0.6 else th["sub"]
            c.create_oval(x - 2, y - 2, x + 2, y + 2, fill=col, outline="")
        c.create_text(44, 25, anchor="w", text="Transcribing…", fill=th["fg"],
                      font=("Segoe UI", 11))
        self._anim_job = self.win.after(90, self._tick_spinner)

    def _draw_text(self, text, color, auto_hide_ms):
        self._cancel_jobs()
        self._mode = "text"
        th = self.theme
        self.canvas.delete("all")
        self.canvas.create_text(120, 23, text=text,
                                fill=color or th["fg"],
                                font=("Segoe UI", 11), width=224)
        self.win.deiconify()
        self._position_window()
        if auto_hide_ms > 0:
            self._hide_job = self.win.after(auto_hide_ms, self._hide)

    def _hide(self):
        self._cancel_jobs()
        self._mode = "idle"
        self.win.withdraw()

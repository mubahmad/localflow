"""Hotkeys settings tab."""

import customtkinter as ctk

from .widgets import HotkeyCapture, bound_switch, section_title

_COMMON_SHORTCUTS = {
    "ctrl+c", "ctrl+v", "ctrl+x", "ctrl+z", "ctrl+a", "ctrl+s",
    "ctrl+shift+esc", "alt+tab", "ctrl+alt+delete", "ctrl+w", "ctrl+t",
}


def build(master, ctx):
    cfg = ctx.cfg
    act = cfg["activation"]

    section_title(master, "Activation mode")
    mode_var = ctk.StringVar(value=act.get("mode", "toggle"))

    def _mode_cb():
        act["mode"] = mode_var.get()

    ctk.CTkRadioButton(master, text="Toggle (press to start, press to stop)",
                       variable=mode_var, value="toggle",
                       command=_mode_cb).pack(fill="x", padx=8, pady=4)
    ctk.CTkRadioButton(master, text="Hold (push-to-talk)",
                       variable=mode_var, value="hold",
                       command=_mode_cb).pack(fill="x", padx=8, pady=4)

    section_title(master, "Toggle hotkey")
    hint = ctk.CTkLabel(master, text="", text_color="orange", anchor="w")

    def _on_hotkey(combo):
        act["hotkey"] = combo
        hint.configure(text="⚠ Common system shortcut — may conflict"
                       if combo in _COMMON_SHORTCUTS else "")

    HotkeyCapture(master, initial=act.get("hotkey", ""),
                  on_change=_on_hotkey).pack(fill="x", padx=8, pady=4)
    hint.pack(fill="x", padx=8)

    section_title(master, "Hold key")

    def _on_holdkey(combo):
        act["hold_key"] = combo

    HotkeyCapture(master, initial=act.get("hold_key", ""),
                  on_change=_on_holdkey).pack(fill="x", padx=8, pady=4)

    section_title(master, "Options")
    bound_switch(master, cfg, "activation", "swallow",
                 "Swallow hotkey (don't pass through to the OS)")

    ctk.CTkLabel(master, text="Hotkey changes apply when you click Save.",
                 text_color="gray").pack(fill="x", padx=8, pady=(12, 0))

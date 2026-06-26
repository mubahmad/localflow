"""General settings tab."""

import customtkinter as ctk

from .widgets import bound_option, bound_switch, section_title

_LANGS = ["auto", "en", "ar", "es", "fr", "de", "it", "pt", "ru", "zh", "ja",
          "ko", "hi", "tr", "nl", "pl"]


def build(master, ctx):
    cfg = ctx.cfg
    section_title(master, "Startup")

    def _autostart_change():
        from .. import autostart
        autostart.set_enabled(cfg["general"]["run_at_login"])

    bound_switch(master, cfg, "general", "run_at_login", "Run at login",
                 on_change=_autostart_change)
    bound_switch(master, cfg, "general", "start_minimized",
                 "Start minimized to tray")

    section_title(master, "Language")
    # language: null => "auto"
    current = cfg["transcription"].get("language") or "auto"
    cfg["transcription"]["_lang_display"] = current

    row = ctk.CTkFrame(master, fg_color="transparent")
    row.pack(fill="x", padx=8, pady=4)
    ctk.CTkLabel(row, text="Default language", width=180, anchor="w").pack(side="left")
    var = ctk.StringVar(value=current)

    def _cb(choice):
        cfg["transcription"]["language"] = None if choice == "auto" else choice

    ctk.CTkOptionMenu(row, variable=var, values=_LANGS, command=_cb).pack(side="left")

    section_title(master, "Updates")
    bound_switch(master, cfg, "general", "check_updates_on_launch",
                 "Check for updates on launch (opt-in, off by default)")

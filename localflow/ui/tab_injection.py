"""Injection settings tab."""

from .widgets import bound_entry, bound_option, bound_switch, section_title


def build(master, ctx):
    cfg = ctx.cfg
    section_title(master, "Injection")
    bound_option(master, cfg, "injection", "method", "Method",
                 ["paste", "type"])
    bound_switch(master, cfg, "injection", "restore_clipboard",
                 "Restore clipboard after paste")
    bound_entry(master, cfg, "injection", "paste_delay_ms", "Paste delay (ms)",
                cast=int)

    import customtkinter as ctk
    ctk.CTkLabel(master,
                 text="Paste is Unicode/Arabic/RTL safe and recommended.\n"
                      "Type simulates keystrokes and can mangle RTL text.",
                 text_color="gray", justify="left").pack(
        fill="x", padx=8, pady=(12, 0))

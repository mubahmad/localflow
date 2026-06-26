"""Appearance settings tab."""

import customtkinter as ctk

from .widgets import bound_option, bound_switch, section_title


def build(master, ctx):
    cfg = ctx.cfg

    section_title(master, "Theme")

    def _theme_change():
        mode = cfg["ui"]["theme"]
        ctk.set_appearance_mode(mode)
        ctx.apply_live()

    bound_option(master, cfg, "ui", "theme", "Appearance",
                 ["system", "light", "dark"], on_change=_theme_change)

    # Accent color
    row = ctk.CTkFrame(master, fg_color="transparent")
    row.pack(fill="x", padx=8, pady=4)
    ctk.CTkLabel(row, text="Accent color", width=180, anchor="w").pack(side="left")
    swatch = ctk.CTkLabel(row, text="    ", fg_color=cfg["ui"].get("accent_color", "#3B82F6"))
    swatch.pack(side="left", padx=8)

    def _pick():
        from tkinter import colorchooser
        color = colorchooser.askcolor(initialcolor=cfg["ui"].get("accent_color"))
        if color and color[1]:
            cfg["ui"]["accent_color"] = color[1]
            swatch.configure(fg_color=color[1])
            ctx.apply_live()

    ctk.CTkButton(row, text="Pick…", width=80, command=_pick).pack(side="left")

    section_title(master, "Overlay")
    bound_switch(master, cfg, "ui", "show_overlay", "Show status overlay",
                 on_change=ctx.apply_live)
    bound_option(master, cfg, "ui", "overlay_position", "Position",
                 ["bottom_center", "bottom_right", "cursor", "custom"],
                 on_change=ctx.apply_live)
    bound_switch(master, cfg, "ui", "vu_meter", "Show VU meter while recording",
                 on_change=ctx.apply_live)
    bound_switch(master, cfg, "ui", "show_result_preview",
                 "Show result preview after injection", on_change=ctx.apply_live)

    section_title(master, "Notifications")
    bound_switch(master, cfg, "ui", "notifications", "Enable toast notifications")

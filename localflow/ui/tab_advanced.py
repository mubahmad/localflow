"""Advanced settings tab: logging, history retention, folders, export/import."""

import logging
import os

import customtkinter as ctk

from .. import paths
from .widgets import bound_option, bound_switch, section_title

logger = logging.getLogger("localflow.ui.tab_advanced")


def build(master, ctx):
    cfg = ctx.cfg

    section_title(master, "Logging")
    bound_option(master, cfg, "logging", "level", "Log level",
                 ["DEBUG", "INFO", "WARNING", "ERROR"])

    row = ctk.CTkFrame(master, fg_color="transparent")
    row.pack(fill="x", padx=8, pady=4)
    ctk.CTkButton(row, text="Open log file", width=130,
                  command=lambda: _open(paths.log_file())).pack(side="left")
    ctk.CTkButton(row, text="Open data folder", width=140,
                  command=lambda: _open(paths.data_dir())).pack(side="left", padx=6)
    ctk.CTkButton(row, text="Open models folder", width=150,
                  command=lambda: _open(paths.models_dir())).pack(side="left")

    section_title(master, "History")
    bound_switch(master, cfg, "history", "enabled", "Enable history")
    bound_option(master, cfg, "history", "retention_mode", "Retention",
                 ["unlimited", "last_n", "last_days"])
    rrow = ctk.CTkFrame(master, fg_color="transparent")
    rrow.pack(fill="x", padx=8, pady=4)
    ctk.CTkLabel(rrow, text="Retention value", width=180, anchor="w").pack(side="left")
    rval = ctk.StringVar(value=str(cfg["history"].get("retention_value", 0)))

    def _rcb(*_):
        try:
            cfg["history"]["retention_value"] = int(rval.get() or 0)
        except Exception:
            pass

    ent = ctk.CTkEntry(rrow, textvariable=rval, width=100)
    ent.pack(side="left")
    rval.trace_add("write", _rcb)

    def _clear_history():
        from tkinter import messagebox
        if messagebox.askyesno("Clear history", "Delete all history?"):
            if ctx.history:
                ctx.history.clear()

    ctk.CTkButton(master, text="Clear history", command=_clear_history,
                  fg_color="#a33").pack(padx=8, pady=6, anchor="w")

    section_title(master, "Settings")
    erow = ctk.CTkFrame(master, fg_color="transparent")
    erow.pack(fill="x", padx=8, pady=4)
    ctk.CTkButton(erow, text="Export settings", width=140,
                  command=lambda: _export(ctx)).pack(side="left")
    ctk.CTkButton(erow, text="Import settings", width=140,
                  command=lambda: _import(ctx)).pack(side="left", padx=6)

    section_title(master, "Elevation")
    ctk.CTkLabel(master,
                 text="Injecting into elevated (admin) windows requires running\n"
                      "LocalFlow as administrator. Set via the shortcut's "
                      "'Run as administrator' flag.",
                 text_color="gray", justify="left").pack(fill="x", padx=8)


def _open(path):
    try:
        os.startfile(path if os.path.isdir(path) else os.path.dirname(path)
                     if not os.path.exists(path) else path)
    except Exception as exc:
        logger.warning("open failed: %s", exc)


def _export(ctx):
    from tkinter import filedialog
    import yaml
    path = filedialog.asksaveasfilename(defaultextension=".yaml",
                                        filetypes=[("YAML", "*.yaml")])
    if path:
        with open(path, "w", encoding="utf-8") as fh:
            yaml.safe_dump(ctx.cfg, fh, sort_keys=False, allow_unicode=True)


def _import(ctx):
    from tkinter import filedialog, messagebox
    import yaml
    path = filedialog.askopenfilename(filetypes=[("YAML", "*.yaml")])
    if not path:
        return
    try:
        with open(path, encoding="utf-8") as fh:
            data = yaml.safe_load(fh) or {}
        ctx.cfg.update(data)
        ctx.save()
        messagebox.showinfo("Import", "Imported. Please restart LocalFlow.")
    except Exception as exc:
        messagebox.showerror("Import", f"Failed: {exc}")

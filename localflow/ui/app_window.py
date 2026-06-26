"""Tabbed Settings window for LocalFlow.

A single resizable CTkToplevel with a tab view. Each tab module exposes
``build(master, ctx)``. Controls are two-way bound to the live config dict and
persisted via ``ctx.save()``. Live-apply is wired through ctx.apply_live().
"""

import logging

import customtkinter as ctk

from . import (tab_advanced, tab_appearance, tab_audio, tab_cleanup,
               tab_general, tab_hotkeys, tab_injection, tab_transcription,
               tab_vocabulary)

logger = logging.getLogger("localflow.ui.app_window")


class SettingsContext:
    """Shared state passed to each tab."""

    def __init__(self, cfg, controller, history, notifier, on_apply_live):
        self.cfg = cfg
        self.controller = controller
        self.history = history
        self.notifier = notifier
        self._on_apply_live = on_apply_live

    def save(self):
        from ..config import save_config
        save_config(self.cfg)

    def apply_live(self):
        """Push live-applicable settings into the running app."""
        try:
            self._on_apply_live()
        except Exception as exc:
            logger.warning("apply_live failed: %s", exc)
        self.save()


class SettingsWindow(ctk.CTkToplevel):
    _TABS = [
        ("General", tab_general),
        ("Hotkeys", tab_hotkeys),
        ("Audio", tab_audio),
        ("Transcription", tab_transcription),
        ("Cleanup", tab_cleanup),
        ("Vocabulary", tab_vocabulary),
        ("Injection", tab_injection),
        ("Appearance", tab_appearance),
        ("Advanced", tab_advanced),
    ]

    def __init__(self, master, ctx: SettingsContext):
        super().__init__(master)
        self.ctx = ctx
        self.title("LocalFlow — Settings")
        self.geometry("760x600")
        self.minsize(680, 520)

        try:
            from .. import paths
            self.after(200, lambda: self.iconbitmap(paths.asset_path("icon.ico")))
        except Exception:
            pass

        self.tabview = ctk.CTkTabview(self)
        self.tabview.pack(fill="both", expand=True, padx=12, pady=(12, 4))

        for name, module in self._TABS:
            tab = self.tabview.add(name)
            scroll = ctk.CTkScrollableFrame(tab)
            scroll.pack(fill="both", expand=True)
            try:
                module.build(scroll, ctx)
            except Exception as exc:
                logger.error("Tab %s failed to build: %s", name, exc)
                ctk.CTkLabel(scroll, text=f"Error building tab: {exc}").pack()

        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(fill="x", padx=12, pady=8)
        ctk.CTkButton(bar, text="Open config folder",
                      command=self._open_config_folder,
                      fg_color="gray30", width=150).pack(side="left")
        ctk.CTkButton(bar, text="Reset to defaults",
                      command=self._reset_defaults,
                      fg_color="gray30", width=140).pack(side="left", padx=8)
        ctk.CTkButton(bar, text="Close", command=self.destroy,
                      width=100).pack(side="right")
        ctk.CTkButton(bar, text="Save", command=self._save,
                      width=100).pack(side="right", padx=8)

    def _save(self):
        self.ctx.apply_live()
        if self.ctx.notifier:
            self.ctx.notifier.notify("LocalFlow", "Settings saved")

    def _open_config_folder(self):
        import os
        from .. import paths
        try:
            os.startfile(paths.data_dir())
        except Exception:
            pass

    def _reset_defaults(self):
        from tkinter import messagebox
        if not messagebox.askyesno("Reset", "Reset all settings to defaults?"):
            return
        from ..config import DEFAULT_CONFIG_TEXT
        import yaml
        defaults = yaml.safe_load(DEFAULT_CONFIG_TEXT)
        # Preserve first_run=false so onboarding doesn't reappear.
        defaults["general"]["first_run"] = False
        self.ctx.cfg.clear()
        self.ctx.cfg.update(defaults)
        self.ctx.save()
        messagebox.showinfo("Reset", "Settings reset. Please restart LocalFlow.")

"""About / Updates window."""

import logging
import threading

import customtkinter as ctk

from .. import __version__

logger = logging.getLogger("localflow.ui.about")


class AboutWindow(ctk.CTkToplevel):
    def __init__(self, master, ctx, on_replay_onboarding=None):
        super().__init__(master)
        self.ctx = ctx
        self.title("About LocalFlow")
        self.geometry("440x380")

        ctk.CTkLabel(self, text="LocalFlow",
                     font=("Segoe UI", 26, "bold")).pack(pady=(24, 4))
        ctk.CTkLabel(self, text=f"Version {__version__}").pack()
        ctk.CTkLabel(self, text="Publisher: Mubaidin",
                     text_color="gray").pack(pady=2)
        ctk.CTkLabel(self, text="Local, private voice dictation. MIT License.",
                     text_color="gray").pack(pady=2)

        self.status = ctk.CTkLabel(self, text="")
        self.status.pack(pady=10)

        ctk.CTkButton(self, text="Check for updates",
                      command=self._check_updates).pack(pady=6)
        if on_replay_onboarding:
            ctk.CTkButton(self, text="Replay onboarding",
                          command=on_replay_onboarding,
                          fg_color="gray30").pack(pady=6)

    def _check_updates(self):
        url = self.ctx.cfg.get("general", {}).get("update_feed_url", "")
        if not url:
            self.status.configure(text="No update feed URL configured.")
            return
        self.status.configure(text="Checking…")
        threading.Thread(target=self._do_check, args=(url,), daemon=True).start()

    def _do_check(self, url):
        try:
            import json
            import urllib.request
            with urllib.request.urlopen(url, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            latest = (data.get("tag_name") or "").lstrip("v")
            page = data.get("html_url", "")
            if latest and _is_newer(latest, __version__):
                msg = f"Update available: {latest}"
                self.after(0, lambda: self.status.configure(text=msg))
                if page:
                    import webbrowser
                    self.after(0, lambda: webbrowser.open(page))
            else:
                self.after(0, lambda: self.status.configure(
                    text="You're up to date."))
        except Exception as exc:
            self.after(0, lambda: self.status.configure(
                text=f"Check failed: {exc}"))


def _is_newer(a, b):
    def parts(v):
        out = []
        for p in v.split("."):
            try:
                out.append(int(p))
            except ValueError:
                out.append(0)
        return out
    return parts(a) > parts(b)

"""First-run onboarding wizard."""

import logging
import threading

import customtkinter as ctk

from ..audio import AudioRecorder
from ..transcriber import AVAILABLE_MODELS, downloaded_models
from .widgets import HotkeyCapture, VUMeter

logger = logging.getLogger("localflow.ui.onboarding")


class OnboardingWizard(ctk.CTkToplevel):
    def __init__(self, master, ctx, on_finish=None):
        super().__init__(master)
        self.ctx = ctx
        self.cfg = ctx.cfg
        self._on_finish = on_finish
        self.title("Welcome to LocalFlow")
        self.geometry("560x460")
        self.step = 0
        self._test_rec = None
        self._test_meter = None

        self.body = ctk.CTkFrame(self, fg_color="transparent")
        self.body.pack(fill="both", expand=True, padx=20, pady=16)

        nav = ctk.CTkFrame(self, fg_color="transparent")
        nav.pack(fill="x", padx=20, pady=12)
        self.back_btn = ctk.CTkButton(nav, text="Back", width=90,
                                      command=self._back)
        self.back_btn.pack(side="left")
        self.next_btn = ctk.CTkButton(nav, text="Next", width=90,
                                      command=self._next)
        self.next_btn.pack(side="right")

        self._steps = [self._welcome, self._mic, self._model, self._hotkey,
                       self._autostart, self._done]
        self._render()

    def _stop_mic_test(self):
        """Stop any in-progress mic test before tearing down widgets."""
        rec = self._test_rec
        self._test_rec = None
        if rec is not None:
            try:
                rec.stop()
            except Exception:
                pass
        meter = getattr(self, "_test_meter", None)
        self._test_meter = None
        if meter is not None:
            try:
                meter.stop()
            except Exception:
                pass

    def _clear(self):
        self._stop_mic_test()
        for c in self.body.winfo_children():
            c.destroy()

    def _render(self):
        self._clear()
        self._steps[self.step]()
        self.back_btn.configure(state="normal" if self.step > 0 else "disabled")
        self.next_btn.configure(
            text="Finish" if self.step == len(self._steps) - 1 else "Next")

    def _next(self):
        if self.step < len(self._steps) - 1:
            self.step += 1
            self._render()
        else:
            self._finish()

    def _back(self):
        if self.step > 0:
            self.step -= 1
            self._render()

    # ---- steps ----

    def _welcome(self):
        ctk.CTkLabel(self.body, text="LocalFlow",
                     font=("Segoe UI", 28, "bold")).pack(pady=(40, 8))
        ctk.CTkLabel(self.body,
                     text="Local, private voice dictation.\n"
                          "Press a key, speak, and text appears in any app.",
                     justify="center").pack()

    def _mic(self):
        ctk.CTkLabel(self.body, text="Step 1 — Test your microphone",
                     font=("Segoe UI", 16, "bold")).pack(pady=8)
        meter = VUMeter(self.body)
        meter.pack(pady=10)
        status = ctk.CTkLabel(self.body, text="")
        status.pack()

        def _test():
            self._stop_mic_test()  # don't stack overlapping tests
            rec = AudioRecorder(self.cfg)
            try:
                rec.start()
            except Exception as exc:
                status.configure(text=f"Mic error: {exc}")
                return
            self._test_rec = rec
            self._test_meter = meter
            meter.set_provider(rec.current_rms)
            meter.start()
            status.configure(text="Speak now… (3s)")

            def _stop():
                # Bail if the user already navigated away.
                if self._test_rec is not rec:
                    return
                self._stop_mic_test()
                if status.winfo_exists():
                    status.configure(text="Looks good!")

            self.after(3000, _stop)

        ctk.CTkButton(self.body, text="Test microphone", command=_test).pack(pady=8)

    def _model(self):
        ctk.CTkLabel(self.body, text="Step 2 — Choose a model",
                     font=("Segoe UI", 16, "bold")).pack(pady=8)
        have = downloaded_models()
        # Device was already resolved at startup; never run CUDA detection here
        # (it loads a model and would freeze the UI).
        device = self.cfg["transcription"].get("device", "cpu")
        rec = "large-v3-turbo" if device == "cuda" else "small"
        ctk.CTkLabel(self.body,
                     text=f"Recommended for your machine: {rec}").pack(pady=4)
        var = ctk.StringVar(value=self.cfg["transcription"].get("model", "auto"))
        ctk.CTkOptionMenu(self.body, variable=var,
                          values=["auto"] + AVAILABLE_MODELS).pack(pady=6)
        status = ctk.CTkLabel(self.body, text="")
        status.pack()

        def _download():
            name = var.get()
            self.cfg["transcription"]["model"] = name
            status.configure(text="Downloading / loading…")
            if self.ctx.controller:
                self.ctx.controller.switch_model(
                    name, on_done=lambda: status.configure(text="Ready ✓"))

        ctk.CTkButton(self.body, text="Download / Apply", command=_download).pack(pady=8)

    def _hotkey(self):
        ctk.CTkLabel(self.body, text="Step 3 — Set your hotkey",
                     font=("Segoe UI", 16, "bold")).pack(pady=8)
        act = self.cfg["activation"]

        def _set(combo):
            act["hotkey"] = combo

        HotkeyCapture(self.body, initial=act.get("hotkey", ""),
                      on_change=_set).pack(pady=10)
        ctk.CTkLabel(self.body, text="(Toggle mode: press to start/stop)").pack()

    def _autostart(self):
        ctk.CTkLabel(self.body, text="Step 4 — Run at login?",
                     font=("Segoe UI", 16, "bold")).pack(pady=8)
        var = ctk.BooleanVar(value=self.cfg["general"].get("run_at_login", False))

        def _cb():
            from .. import autostart
            self.cfg["general"]["run_at_login"] = var.get()
            autostart.set_enabled(var.get())

        ctk.CTkSwitch(self.body, text="Start LocalFlow when I log in",
                      variable=var, command=_cb).pack(pady=20)

    def _done(self):
        ctk.CTkLabel(self.body, text="You're all set! 🎉",
                     font=("Segoe UI", 20, "bold")).pack(pady=20)
        hk = self.cfg["activation"].get("hotkey", "")
        ctk.CTkLabel(self.body,
                     text=f"Focus any text field and press  {hk}  to dictate.\n"
                          "Right-click the tray icon for settings and history.",
                     justify="center").pack()

    def _finish(self):
        self._stop_mic_test()
        self.cfg["general"]["first_run"] = False
        # apply_live persists config AND re-registers the chosen hotkey.
        try:
            self.ctx.apply_live()
        except Exception:
            self.ctx.save()
        if self._on_finish:
            self._on_finish()
        self.destroy()

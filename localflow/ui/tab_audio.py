"""Audio settings tab with device picker, level meter and test."""

import logging
import threading

import customtkinter as ctk

from ..audio import AudioRecorder
from .widgets import VUMeter, bound_entry, section_title

logger = logging.getLogger("localflow.ui.tab_audio")


def build(master, ctx):
    cfg = ctx.cfg
    section_title(master, "Input device")

    devices = AudioRecorder.list_devices()
    labels = ["Default"] + [f"{d['index']}: {d['name'][:40]}" for d in devices]
    index_by_label = {labels[0]: None}
    for d in devices:
        index_by_label[f"{d['index']}: {d['name'][:40]}"] = d["index"]

    current = cfg["audio"].get("input_device")
    current_label = "Default"
    for lbl, idx in index_by_label.items():
        if idx == current:
            current_label = lbl
            break

    row = ctk.CTkFrame(master, fg_color="transparent")
    row.pack(fill="x", padx=8, pady=4)
    var = ctk.StringVar(value=current_label)

    def _cb(choice):
        idx = index_by_label.get(choice)
        cfg["audio"]["input_device"] = idx
        if ctx.controller:
            ctx.controller.switch_microphone(idx)

    ctk.CTkOptionMenu(row, variable=var, values=labels, command=_cb,
                      width=320).pack(side="left")
    ctk.CTkButton(row, text="Refresh", width=90,
                  command=lambda: _refresh(master, ctx)).pack(side="left", padx=8)

    section_title(master, "Input level test")
    meter = VUMeter(master)
    meter.pack(fill="x", padx=8, pady=6)

    status = ctk.CTkLabel(master, text="", anchor="w")
    status.pack(fill="x", padx=8)

    state = {"rec": None}

    def _test():
        if state["rec"] is not None:
            return
        rec = AudioRecorder(cfg)
        try:
            rec.start()
        except Exception as exc:
            status.configure(text=f"Mic error: {exc}")
            return
        state["rec"] = rec
        meter.set_provider(rec.current_rms)
        meter.start()
        status.configure(text="Recording 3s…")

        def _stop():
            import numpy as np
            if state["rec"] is not rec:
                return
            audio = rec.stop()
            meter.stop()
            state["rec"] = None
            try:
                if not status.winfo_exists():
                    return
                peak = float(np.max(np.abs(audio))) if len(audio) else 0.0
                status.configure(text=f"Captured {rec.duration_of(audio):.1f}s, "
                                      f"peak level {peak:.2f}")
            except Exception:
                pass

        master.after(3000, _stop)

    ctk.CTkButton(master, text="Test (record 3s)", command=_test).pack(
        padx=8, pady=6, anchor="w")

    section_title(master, "Limits")
    bound_entry(master, cfg, "audio", "max_recording_seconds",
                "Max recording seconds", cast=float)
    bound_entry(master, cfg, "audio", "min_recording_seconds",
                "Min recording seconds", cast=float)


def _refresh(master, ctx):
    for child in master.winfo_children():
        child.destroy()
    build(master, ctx)

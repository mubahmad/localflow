"""Transcription settings tab: device, model (with download), compute, etc."""

import logging

import customtkinter as ctk

from ..transcriber import AVAILABLE_MODELS, downloaded_models
from .widgets import bound_entry, bound_option, bound_switch, section_title

logger = logging.getLogger("localflow.ui.tab_transcription")


def build(master, ctx):
    cfg = ctx.cfg

    section_title(master, "Device")
    bound_option(master, cfg, "transcription", "device", "Device",
                 ["auto", "cuda", "cpu"])
    bound_option(master, cfg, "transcription", "compute_type", "Compute type",
                 ["auto", "float16", "int8", "int8_float16", "float32"])

    gpu_count = _cuda_device_count()
    cap = (f"GPU detected: {gpu_count} CUDA device(s) available."
           if gpu_count > 0 else
           "No CUDA GPU detected — CPU will be used.")
    ctk.CTkLabel(master, text=cap, text_color="gray",
                 anchor="w").pack(fill="x", padx=8)
    ctk.CTkLabel(master,
                 text="Tip: choose 'cuda' + 'float16' for GPU. Click "
                      "'Apply' below to load it.",
                 text_color="gray", anchor="w").pack(fill="x", padx=8)

    section_title(master, "Model")
    have = downloaded_models()
    current = cfg["transcription"].get("model", "auto")

    row = ctk.CTkFrame(master, fg_color="transparent")
    row.pack(fill="x", padx=8, pady=4)
    ctk.CTkLabel(row, text="Model", width=180, anchor="w").pack(side="left")
    model_var = ctk.StringVar(value=current)
    values = ["auto"] + AVAILABLE_MODELS
    ctk.CTkOptionMenu(row, variable=model_var, values=values).pack(side="left")

    status = ctk.CTkLabel(master, text=_model_status(current, have), anchor="w")
    status.pack(fill="x", padx=8)

    def _refresh_status(*_):
        status.configure(text=_model_status(model_var.get(),
                                            downloaded_models()))

    model_var.trace_add("write", _refresh_status)

    def _apply_model():
        name = model_var.get()
        cfg["transcription"]["model"] = name
        ctx.save()  # persist device + compute_type + model choice
        dev = cfg["transcription"].get("device")
        status.configure(text=f"Loading on {dev}… this may take a while")
        if ctx.controller:
            # switch_model rebuilds the transcriber from cfg (device + compute
            # + model), so this applies the device choice too.
            ctx.controller.switch_model(
                name, on_done=lambda: master.after(0, _refresh_status))

    ctk.CTkButton(master, text="Apply (device + model)",
                  command=_apply_model).pack(padx=8, pady=8, anchor="w")

    section_title(master, "Decoding")
    # Beam size slider 1..10
    brow = ctk.CTkFrame(master, fg_color="transparent")
    brow.pack(fill="x", padx=8, pady=4)
    ctk.CTkLabel(brow, text="Beam size", width=180, anchor="w").pack(side="left")
    beam_val = ctk.CTkLabel(brow, text=str(cfg["transcription"].get("beam_size", 5)))
    beam_val.pack(side="right")

    def _beam(v):
        cfg["transcription"]["beam_size"] = int(float(v))
        beam_val.configure(text=str(int(float(v))))

    ctk.CTkSlider(brow, from_=1, to=10, number_of_steps=9, command=_beam).pack(
        side="left", fill="x", expand=True, padx=8)

    bound_switch(master, cfg, "transcription", "vad_filter",
                 "VAD filter (silence removal)")

    section_title(master, "Initial prompt (vocabulary bias)")
    prompt = ctk.CTkTextbox(master, height=70)
    prompt.pack(fill="x", padx=8, pady=4)
    prompt.insert("1.0", cfg["transcription"].get("initial_prompt") or "")

    def _save_prompt(_):
        text = prompt.get("1.0", "end").strip()
        cfg["transcription"]["initial_prompt"] = text or None

    prompt.bind("<FocusOut>", _save_prompt)
    ctk.CTkLabel(master, text="Biases recognition toward names/jargon.",
                 text_color="gray").pack(fill="x", padx=8)


def _model_status(name, have):
    if name == "auto":
        return "Auto: resolves to large-v3-turbo (GPU) or small (CPU)."
    return f"{name}: " + ("Downloaded ✓" if name in have else "Not downloaded")


def _cuda_device_count() -> int:
    """Number of usable CUDA devices (cheap; no model load)."""
    try:
        from ..cuda_paths import register_cuda_dll_dirs
        register_cuda_dll_dirs()
        import ctranslate2
        return int(ctranslate2.get_cuda_device_count())
    except Exception:
        return 0

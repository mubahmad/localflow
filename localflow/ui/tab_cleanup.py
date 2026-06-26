"""Cleanup settings tab, including the optional LLM hook."""

import logging
import threading

import customtkinter as ctk

from .widgets import bound_entry, bound_option, bound_switch, section_title

logger = logging.getLogger("localflow.ui.tab_cleanup")


def build(master, ctx):
    cfg = ctx.cfg
    c = cfg["cleanup"]

    section_title(master, "Rules")
    bound_switch(master, cfg, "cleanup", "remove_fillers", "Remove filler words")
    bound_switch(master, cfg, "cleanup", "trim_whitespace", "Trim whitespace")
    bound_switch(master, cfg, "cleanup", "collapse_spaces", "Collapse spaces")
    bound_switch(master, cfg, "cleanup", "capitalize_first",
                 "Capitalize first letter")

    section_title(master, "Filler words")
    fillers = ctk.CTkTextbox(master, height=60)
    fillers.pack(fill="x", padx=8, pady=4)
    fillers.insert("1.0", ", ".join(c.get("filler_words", [])))

    def _save_fillers(_):
        raw = fillers.get("1.0", "end")
        c["filler_words"] = [w.strip() for w in raw.replace("\n", ",").split(",")
                             if w.strip()]

    fillers.bind("<FocusOut>", _save_fillers)

    section_title(master, "LLM cleanup (optional, off by default)")
    llm = c.setdefault("llm", {})
    bound_switch(master, c, "llm", "enabled", "Enable LLM cleanup")
    bound_option(master, c, "llm", "provider", "Provider",
                 ["ollama", "anthropic", "openai"])
    bound_entry(master, c, "llm", "endpoint", "Endpoint", width=300)
    bound_entry(master, c, "llm", "model", "Model", width=200)

    ctk.CTkLabel(master, text="System prompt", anchor="w").pack(
        fill="x", padx=8, pady=(8, 0))
    sysp = ctk.CTkTextbox(master, height=70)
    sysp.pack(fill="x", padx=8, pady=4)
    sysp.insert("1.0", llm.get("system_prompt", ""))

    def _save_sysp(_):
        llm["system_prompt"] = sysp.get("1.0", "end").strip()

    sysp.bind("<FocusOut>", _save_sysp)

    result = ctk.CTkLabel(master, text="", anchor="w", text_color="gray")
    result.pack(fill="x", padx=8)

    def _test():
        _save_sysp(None)
        result.configure(text="Testing…")

        def _work():
            from ..cleaner import _llm_cleanup
            try:
                out = _llm_cleanup("um this is a test", llm)
                master.after(0, lambda: result.configure(
                    text=f"OK: {out[:80]}"))
            except Exception as exc:
                master.after(0, lambda: result.configure(
                    text=f"Failed: {exc}"))

        threading.Thread(target=_work, daemon=True).start()

    ctk.CTkButton(master, text="Test LLM", command=_test).pack(
        padx=8, pady=6, anchor="w")
    ctk.CTkLabel(master, text="API keys read from env vars only; never stored.",
                 text_color="gray").pack(fill="x", padx=8)

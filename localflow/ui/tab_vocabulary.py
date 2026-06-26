"""Vocabulary tab: custom replacements, snippets, and dictionary bias terms."""

import csv
import logging
from tkinter import filedialog, simpledialog, ttk

import customtkinter as ctk

from .widgets import section_title

logger = logging.getLogger("localflow.ui.tab_vocabulary")


def build(master, ctx):
    cfg = ctx.cfg

    # ---- Custom replacements (dict in cleanup.custom_replacements) ----
    section_title(master, "Custom replacements (match → replacement)")
    repl = cfg["cleanup"].setdefault("custom_replacements", {})
    _dict_table(master, repl, "Match", "Replacement", ctx)

    # ---- Snippets (vocabulary.snippets) ----
    section_title(master, "Snippets / text expansion (trigger → expansion)")
    snippets = cfg.setdefault("vocabulary", {}).setdefault("snippets", {})
    _dict_table(master, snippets, "Trigger", "Expansion", ctx)

    # ---- Dictionary bias terms (vocabulary.dictionary_terms) ----
    section_title(master, "Dictionary / bias terms")
    terms = cfg.setdefault("vocabulary", {}).setdefault("dictionary_terms", [])
    _list_table(master, terms, ctx)


def _dict_table(master, data: dict, col1, col2, ctx):
    frame = ctk.CTkFrame(master)
    frame.pack(fill="x", padx=8, pady=4)
    tree = ttk.Treeview(frame, columns=("k", "v"), show="headings", height=5)
    tree.heading("k", text=col1)
    tree.heading("v", text=col2)
    tree.column("k", width=200)
    tree.column("v", width=320)
    tree.pack(side="left", fill="x", expand=True)

    def _reload():
        tree.delete(*tree.get_children())
        for k, v in data.items():
            tree.insert("", "end", values=(k, v))

    def _add():
        k = simpledialog.askstring(col1, f"{col1}:", parent=master)
        if not k:
            return
        v = simpledialog.askstring(col2, f"{col2}:", parent=master) or ""
        data[k] = v
        _reload()
        ctx.save()

    def _edit():
        sel = tree.selection()
        if not sel:
            return
        old_k, old_v = tree.item(sel[0])["values"]
        new_v = simpledialog.askstring(col2, f"{col2}:", initialvalue=str(old_v),
                                       parent=master)
        if new_v is not None:
            data[str(old_k)] = new_v
            _reload()
            ctx.save()

    def _delete():
        sel = tree.selection()
        if not sel:
            return
        k = str(tree.item(sel[0])["values"][0])
        data.pop(k, None)
        _reload()
        ctx.save()

    def _import():
        path = filedialog.askopenfilename(filetypes=[("CSV", "*.csv")])
        if not path:
            return
        try:
            with open(path, newline="", encoding="utf-8") as fh:
                for r in csv.reader(fh):
                    if len(r) >= 2:
                        data[r[0]] = r[1]
            _reload()
            ctx.save()
        except Exception as exc:
            logger.warning("Import failed: %s", exc)

    def _export():
        path = filedialog.asksaveasfilename(defaultextension=".csv",
                                            filetypes=[("CSV", "*.csv")])
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh)
                for k, v in data.items():
                    w.writerow([k, v])
        except Exception as exc:
            logger.warning("Export failed: %s", exc)

    btns = ctk.CTkFrame(frame, fg_color="transparent")
    btns.pack(side="left", fill="y", padx=6)
    for label, cmd in [("Add", _add), ("Edit", _edit), ("Delete", _delete),
                       ("Import", _import), ("Export", _export)]:
        ctk.CTkButton(btns, text=label, width=80, command=cmd).pack(pady=2)

    _reload()


def _list_table(master, terms: list, ctx):
    frame = ctk.CTkFrame(master)
    frame.pack(fill="x", padx=8, pady=4)
    tree = ttk.Treeview(frame, columns=("t",), show="headings", height=4)
    tree.heading("t", text="Term")
    tree.column("t", width=300)
    tree.pack(side="left", fill="x", expand=True)

    def _reload():
        tree.delete(*tree.get_children())
        for t in terms:
            tree.insert("", "end", values=(t,))

    def _add():
        t = simpledialog.askstring("Term", "Term:", parent=master)
        if t:
            terms.append(t)
            _reload()
            ctx.save()

    def _delete():
        sel = tree.selection()
        if not sel:
            return
        t = tree.item(sel[0])["values"][0]
        if t in terms:
            terms.remove(t)
        _reload()
        ctx.save()

    def _apply_prompt():
        existing = ctx.cfg["transcription"].get("initial_prompt") or ""
        joined = ", ".join(str(t) for t in terms)
        ctx.cfg["transcription"]["initial_prompt"] = (
            (existing + " " + joined).strip() if existing else joined)
        ctx.save()

    btns = ctk.CTkFrame(frame, fg_color="transparent")
    btns.pack(side="left", fill="y", padx=6)
    ctk.CTkButton(btns, text="Add", width=80, command=_add).pack(pady=2)
    ctk.CTkButton(btns, text="Delete", width=80, command=_delete).pack(pady=2)
    ctk.CTkButton(btns, text="Apply to initial prompt", width=160,
                  command=_apply_prompt).pack(pady=2)

    _reload()

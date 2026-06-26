"""History window: searchable table of past dictations."""

import logging
from tkinter import filedialog, ttk

import customtkinter as ctk

logger = logging.getLogger("localflow.ui.history")


class HistoryWindow(ctk.CTkToplevel):
    def __init__(self, master, history, cfg):
        super().__init__(master)
        self.history = history
        self.cfg = cfg
        self.title("LocalFlow — History")
        self.geometry("820x540")

        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=12, pady=8)
        self.search_var = ctk.StringVar()
        ctk.CTkEntry(top, textvariable=self.search_var,
                     placeholder_text="Search…", width=300).pack(side="left")
        ctk.CTkButton(top, text="Search", width=90,
                      command=self.reload).pack(side="left", padx=6)
        ctk.CTkButton(top, text="Export", width=90,
                      command=self._export).pack(side="right")
        ctk.CTkButton(top, text="Clear all", width=90, fg_color="#a33",
                      command=self._clear).pack(side="right", padx=6)

        cols = ("when", "lang", "dur", "words", "preview")
        self.tree = ttk.Treeview(self, columns=cols, show="headings")
        for c, w, t in [("when", 140, "Time"), ("lang", 50, "Lang"),
                        ("dur", 60, "Dur(s)"), ("words", 60, "Words"),
                        ("preview", 480, "Preview")]:
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w)
        self.tree.pack(fill="both", expand=True, padx=12, pady=4)
        self._rows = {}

        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.pack(fill="x", padx=12, pady=8)
        ctk.CTkButton(actions, text="Copy", command=self._copy).pack(side="left")
        ctk.CTkButton(actions, text="Re-insert", command=self._reinsert).pack(
            side="left", padx=6)
        ctk.CTkButton(actions, text="Delete", command=self._delete,
                      fg_color="#a33").pack(side="left")

        self.reload()

    def reload(self):
        self.tree.delete(*self.tree.get_children())
        self._rows.clear()
        for r in self.history.list(self.search_var.get().strip()):
            text = r["text"]
            preview = (text[:80] + "…") if len(text) > 80 else text
            iid = self.tree.insert("", "end", values=(
                r["created_at"], r["language"] or "", r["duration_s"] or "",
                r["word_count"] or "", preview))
            self._rows[iid] = r

    def _selected(self):
        sel = self.tree.selection()
        return self._rows.get(sel[0]) if sel else None

    def _copy(self):
        r = self._selected()
        if r:
            import pyperclip
            pyperclip.copy(r["text"])

    def _reinsert(self):
        r = self._selected()
        if r:
            from ..injector import inject_text
            self.after(300, lambda: inject_text(r["text"], self.cfg))

    def _delete(self):
        r = self._selected()
        if r:
            self.history.delete(r["id"])
            self.reload()

    def _clear(self):
        from tkinter import messagebox
        if messagebox.askyesno("Clear", "Delete all history?"):
            self.history.clear()
            self.reload()

    def _export(self):
        path = filedialog.asksaveasfilename(defaultextension=".txt",
                                            filetypes=[("Text", "*.txt"),
                                                       ("CSV", "*.csv")])
        if not path:
            return
        rows = self.history.list(limit=10_000_000)
        try:
            if path.endswith(".csv"):
                import csv
                with open(path, "w", newline="", encoding="utf-8") as fh:
                    w = csv.writer(fh)
                    w.writerow(["created_at", "language", "duration_s",
                                "word_count", "text"])
                    for r in rows:
                        w.writerow([r["created_at"], r["language"],
                                    r["duration_s"], r["word_count"], r["text"]])
            else:
                with open(path, "w", encoding="utf-8") as fh:
                    for r in rows:
                        fh.write(f"[{r['created_at']}] {r['text']}\n")
        except Exception as exc:
            logger.warning("Export failed: %s", exc)

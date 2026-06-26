"""Statistics dashboard window."""

import customtkinter as ctk

from .. import stats as stats_mod


class StatsWindow(ctk.CTkToplevel):
    def __init__(self, master, history):
        super().__init__(master)
        self.history = history
        self.title("LocalFlow — Statistics")
        self.geometry("620x560")

        data = stats_mod.compute(history)

        ctk.CTkLabel(self, text="Usage Statistics",
                     font=("Segoe UI", 18, "bold")).pack(pady=12)

        grid = ctk.CTkFrame(self)
        grid.pack(fill="x", padx=16, pady=8)
        saved = data["time_saved_minutes"]
        saved_txt = (f"{saved/60:.1f} h" if saved >= 60 else f"{saved:.0f} min")
        cards = [
            ("Total words", f"{data['total_words']:,}"),
            ("Sessions", str(data["total_sessions"])),
            ("Avg words/session", str(data["avg_words_per_session"])),
            ("Est. time saved", saved_txt),
            ("Dictation time", f"{data['total_duration_minutes']:.0f} min"),
            ("Busiest day", data["busiest_day"] or "—"),
        ]
        for i, (label, value) in enumerate(cards):
            card = ctk.CTkFrame(grid)
            card.grid(row=i // 2, column=i % 2, padx=8, pady=8, sticky="ew")
            grid.grid_columnconfigure(i % 2, weight=1)
            ctk.CTkLabel(card, text=value,
                         font=("Segoe UI", 22, "bold")).pack(pady=(10, 0))
            ctk.CTkLabel(card, text=label, text_color="gray").pack(pady=(0, 10))

        ctk.CTkLabel(self, text="Words per day (last 30 days)",
                     font=("Segoe UI", 13, "bold")).pack(pady=(12, 4))
        self._draw_bars(data["series_30d"])

    def _draw_bars(self, series):
        import tkinter as tk
        w, h = 560, 160
        canvas = tk.Canvas(self, width=w, height=h, highlightthickness=0,
                           bg="#2b2b2b")
        canvas.pack(padx=16, pady=8)
        peak = max((v for _, v in series), default=0) or 1
        n = len(series)
        bw = w / n
        for i, (day, val) in enumerate(series):
            bh = (val / peak) * (h - 20)
            x0 = i * bw + 2
            canvas.create_rectangle(x0, h - bh - 4, x0 + bw - 3, h - 4,
                                    fill="#3B82F6", outline="")

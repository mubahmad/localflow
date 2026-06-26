"""Usage statistics derived from the history store.

Pure local computation; no external libraries. Estimated time saved assumes a
45 wpm typing baseline minus actual dictation time.
"""

import logging
from collections import Counter
from datetime import datetime, timedelta

logger = logging.getLogger("localflow.stats")

TYPING_WPM = 45.0


def compute(history) -> dict:
    rows = history.all_rows()
    total_words = sum((r["word_count"] or 0) for r in rows)
    total_sessions = len(rows)
    total_duration = sum((r["duration_s"] or 0.0) for r in rows)

    avg_words = (total_words / total_sessions) if total_sessions else 0.0

    # Time saved = (words / wpm) minutes of typing - actual dictation minutes.
    typing_minutes = total_words / TYPING_WPM if total_words else 0.0
    dictation_minutes = total_duration / 60.0
    time_saved_minutes = max(0.0, typing_minutes - dictation_minutes)

    # Busiest day + last-30-days series (by date).
    by_day = Counter()
    for r in rows:
        try:
            day = r["created_at"][:10]
            by_day[day] += (r["word_count"] or 0)
        except Exception:
            continue

    busiest_day = max(by_day.items(), key=lambda kv: kv[1])[0] if by_day else None

    today = datetime.now().date()
    series = []
    for i in range(29, -1, -1):
        d = (today - timedelta(days=i)).isoformat()
        series.append((d, by_day.get(d, 0)))

    return {
        "total_words": total_words,
        "total_sessions": total_sessions,
        "avg_words_per_session": round(avg_words, 1),
        "time_saved_minutes": round(time_saved_minutes, 1),
        "busiest_day": busiest_day,
        "series_30d": series,
        "total_duration_minutes": round(dictation_minutes, 1),
    }

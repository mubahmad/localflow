"""Text cleanup pipeline for LocalFlow.

Rule-based by default and fully offline. An optional LLM hook exists but is
disabled unless explicitly enabled in config; on any failure it falls back to
the rule-based result so injection is never blocked.
"""

import logging
import os
import re

logger = logging.getLogger("localflow.cleaner")


def clean_text(text: str, cfg: dict) -> str:
    """Apply the cleanup pipeline in order and return the cleaned text."""
    if not text:
        return ""

    c = cfg.get("cleanup", {})

    if c.get("trim_whitespace", True):
        text = text.strip()

    if c.get("collapse_spaces", True):
        text = re.sub(r"\s+", " ", text).strip()

    if c.get("remove_fillers", True):
        text = _remove_fillers(text, c.get("filler_words", []))

    text = _apply_replacements(text, c.get("custom_replacements", {}) or {})

    # Snippet / text expansion: spoken trigger -> expansion, after replacements.
    snippets = cfg.get("vocabulary", {}).get("snippets", {}) or {}
    text = _apply_replacements(text, snippets)

    if c.get("capitalize_first", True):
        text = _capitalize_first(text)

    # Re-collapse any double spaces introduced by filler removal.
    if c.get("collapse_spaces", True):
        text = re.sub(r"\s{2,}", " ", text).strip()
        text = re.sub(r"\s+([,.!?;:])", r"\1", text)

    llm_cfg = c.get("llm", {}) or {}
    if llm_cfg.get("enabled"):
        try:
            text = _llm_cleanup(text, llm_cfg)
        except Exception as exc:
            logger.warning("LLM cleanup failed (%s); using rule-based result", exc)

    return text


def _remove_fillers(text: str, fillers) -> str:
    if not fillers:
        return text
    # Whole-word, case-insensitive. Escape each filler; allow hyphenated ones.
    pattern = r"\b(?:%s)\b" % "|".join(re.escape(f) for f in fillers)
    return re.sub(pattern, "", text, flags=re.IGNORECASE)


def _apply_replacements(text: str, replacements: dict) -> str:
    """Case-insensitive key match; replacement casing preserved."""
    for key, value in replacements.items():
        if not key:
            continue
        pattern = re.compile(re.escape(key), flags=re.IGNORECASE)
        text = pattern.sub(lambda _m, v=value: v, text)
    return text


def _capitalize_first(text: str) -> str:
    for i, ch in enumerate(text):
        if ch.isalpha():
            return text[:i] + ch.upper() + text[i + 1:]
    return text


def _llm_cleanup(text: str, llm_cfg: dict) -> str:
    """Route text through a local or hosted LLM. Returns cleaned text.

    Provider keys for anthropic/openai are read from environment variables only,
    never from config and never logged.
    """
    provider = llm_cfg.get("provider", "ollama")
    system_prompt = llm_cfg.get("system_prompt", "")
    model = llm_cfg.get("model", "")

    if provider == "ollama":
        import json
        import urllib.request

        endpoint = llm_cfg.get("endpoint", "http://localhost:11434/api/generate")
        payload = json.dumps({
            "model": model,
            "system": system_prompt,
            "prompt": text,
            "stream": False,
        }).encode("utf-8")
        req = urllib.request.Request(
            endpoint, data=payload, headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        result = (data.get("response") or "").strip()
        return result or text

    if provider == "anthropic":
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise RuntimeError("ANTHROPIC_API_KEY not set")
        from anthropic import Anthropic

        client = Anthropic(api_key=api_key)
        msg = client.messages.create(
            model=model or "claude-haiku-4-5-20251001",
            max_tokens=1024,
            system=system_prompt,
            messages=[{"role": "user", "content": text}],
        )
        parts = [b.text for b in msg.content if getattr(b, "type", "") == "text"]
        result = "".join(parts).strip()
        return result or text

    if provider == "openai":
        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY not set")
        from openai import OpenAI

        client = OpenAI(api_key=api_key)
        resp = client.chat.completions.create(
            model=model or "gpt-4o-mini",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": text},
            ],
        )
        result = (resp.choices[0].message.content or "").strip()
        return result or text

    raise RuntimeError(f"Unknown LLM provider: {provider}")

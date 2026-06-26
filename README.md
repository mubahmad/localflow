# LocalFlow

A **local, free, single-user voice-dictation tool for Windows 11**. Press a key,
speak, and cleaned-up text is pasted into whatever app has focus — browser,
VS Code, Slack, Word, terminal, web forms. Inspired by Wispr Flow, but runs
**100% locally**: no audio, text, or telemetry leaves your machine, and no API
keys are required.

Handles **English and Arabic** (including right-to-left text) by injecting via
clipboard paste rather than simulated typing.

---

## Features

- Global hotkey activation — **toggle** (press to start/stop) or **hold**
  (press-to-talk) modes.
- Local speech-to-text via [`faster-whisper`](https://github.com/SYSTRAN/faster-whisper).
- Automatic GPU (CUDA) detection with clean CPU fallback.
- Rule-based transcript cleanup (filler removal, whitespace, custom
  replacements). Optional, disabled-by-default local LLM cleanup hook.
- Unicode/Arabic/RTL-safe clipboard-paste injection, with clipboard restore.
- Non-focus-stealing status overlay + system tray (Pause/Resume, open config,
  reload config, quit).

---

## Requirements

- **Windows 11**, 64-bit.
- **Python 3.11.x** (do not use 3.12+). Install from python.org and ensure
  `py -3.11` works.
- A working microphone.
- *(Optional)* An NVIDIA GPU with a recent driver and the cuBLAS/cuDNN runtime
  libraries CTranslate2 needs. If absent, LocalFlow auto-falls back to CPU.

---

## Setup & Run

```bat
git clone <this repo>
cd localflow
run.bat
```

`run.bat` creates a virtual environment in `.venv`, installs dependencies, and
launches the app. On first run it also writes a default `config.yaml` and
downloads the Whisper model into `models/` (this can take a while).

Manual equivalent:

```bat
py -3.11 -m venv .venv
call .venv\Scripts\activate
pip install -r requirements.txt
python -m localflow
```

---

## Usage

1. Launch LocalFlow. A tray icon appears; the model loads (overlay shows
   "Loading model…").
2. Focus any text field.
3. **Toggle mode (default):** press `Ctrl+Alt+Space` → overlay shows
   "● Recording". Speak. Press again → "Transcribing…" → text is pasted.
4. **Hold mode:** hold the configured key while speaking; release to transcribe.

Right-click the tray icon for **Pause/Resume**, **Open config folder**,
**Reload config**, and **Quit**.

---

## Configuration

All settings live in `config.yaml` (auto-generated, commented). Edit values and
either restart, or use **Reload config** from the tray (applies cleanup,
injection, and UI changes live; device/model and hotkey changes need a restart).

### Changing the hotkey (the one open knob)

In `config.yaml` under `activation`:

```yaml
activation:
  mode: "toggle"            # "toggle" | "hold"
  hotkey: "ctrl+alt+space"  # used in toggle mode
  hold_key: "right ctrl"    # used in hold mode
  swallow: false            # true = don't pass the key through to the OS
```

Use [`keyboard`](https://github.com/boppreh/keyboard) key names (e.g.
`ctrl+alt+space`, `right ctrl`, `f9`).

### Selecting a microphone

List input devices and their indices:

```bat
python -m sounddevice
```

Set `audio.input_device` to the integer index (or leave `null` for the default
mic).

### GPU vs CPU

For the GPU path, CTranslate2 needs the cuBLAS/cuDNN runtime libraries. The
easiest way to get them is the bundled wheels:

```bat
.venv\Scripts\python -m pip install -r requirements-gpu.txt
```

LocalFlow registers their DLL directories automatically on startup
(`localflow/cuda_paths.py`) — no PATH editing needed. The CUDA probe runs a tiny
real inference, so if those libraries are missing it cleanly falls back to CPU.

- `transcription.device: auto` picks CUDA if available, else CPU.
- On CUDA, the default model is `large-v3-turbo` (`float16`).
- On CPU, the default model is `small` (`int8`) — slower but fully functional.
- Both defaults are multilingual (English + Arabic). Do not use a `.en` model if
  you need Arabic.

### Language

`transcription.language: null` auto-detects per utterance, so English and Arabic
both work without switching. Set `"en"` or `"ar"` to force one.

### Optional LLM cleanup

Disabled by default and never touches the network unless enabled. Under
`cleanup.llm`, set `enabled: true` and choose a provider:

- `ollama` — POSTs to a local endpoint (default
  `http://localhost:11434/api/generate`).
- `anthropic` / `openai` — read the API key from the `ANTHROPIC_API_KEY` /
  `OPENAI_API_KEY` environment variable (never from config, never logged).

If the LLM call fails, LocalFlow falls back to the rule-based result.

### Injection method

`injection.method: paste` (default) is Unicode/Arabic/RTL safe and restores your
prior clipboard. `type` simulates keystrokes and **can mangle Arabic/RTL text** —
not recommended.

---

## Windows caveats

1. **Run as Administrator.** The `keyboard` library generally needs admin rights
   to (a) capture global hotkeys reliably and (b) inject text into elevated
   windows (e.g. an admin terminal). Right-click `run.bat` → **Run as
   administrator**.
2. **Antivirus / Defender.** `keyboard` may be flagged as keylogger-class
   software. This is expected — allow it.

---

## Logging

Logs go to `localflow.log` (rotating) and the console. Set the level in
`config.yaml` under `logging.level`. Clipboard contents, transcripts (at INFO+),
and API keys are never logged.

---

## Optional: build a standalone exe

```bat
pip install pyinstaller
pyinstaller --noconsole --name LocalFlow -m localflow
```

The `models/` cache and `config.yaml` live next to the resulting exe.

To run at login, place a shortcut to `LocalFlow.exe` (or `run.bat`) in your
Startup folder (`shell:startup`).

---

## Project layout

```
localflow/
├─ run.bat
├─ requirements.txt
├─ config.yaml            # generated on first run
├─ README.md
├─ DECISIONS.md
├─ localflow/             # package
└─ models/                # model cache
```

See `DECISIONS.md` for the few implementation gaps that were resolved.

---

# v2 — Installable app & full UI

LocalFlow v2 adds a complete UI and a Windows installer on top of the v1
pipeline. The dictation behavior (hotkey → capture → faster-whisper → cleanup →
paste) is unchanged.

## Data locations

Nothing is written inside the install folder. User data lives at:

| What | Location |
|---|---|
| Config, logs, history DB | `%APPDATA%\LocalFlow` |
| Downloaded models | `%LOCALAPPDATA%\LocalFlow\models` |
| Installed program (per-user) | `%LOCALAPPDATA%\Programs\LocalFlow` |

## UI tour

- **Tray icon** — dynamic per state (idle/recording/transcribing/paused).
  Left-click opens Settings. Right-click: status, Pause/Resume, **Microphone**
  and **Model** quick-switch submenus, Settings / History / Statistics, Run at
  login, Reload config, Open log, Restart, Quit.
- **Status overlay** — rounded pill, always-on-top, never steals focus.
  Recording shows a live VU meter + timer; transcribing shows a spinner.
  Draggable (position is remembered). Optional result preview.
- **Settings** — tabbed window (General, Hotkeys, Audio, Transcription, Cleanup,
  Vocabulary, Injection, Appearance, Advanced). Most changes apply live; hotkey
  and device/model swaps that need a reload say so.
- **Hotkey capture** — “Press keys…” records your next combo.
- **Vocabulary** — editable tables for custom replacements, snippet/text
  expansion, and dictionary bias terms (compiled into the model’s initial
  prompt).
- **History** — searchable table of past dictations; copy / re-insert / delete /
  export; honors the enable + retention settings.
- **Statistics** — total words, sessions, estimated time saved, 30-day chart.
- **Onboarding** — first-run wizard (mic test → model → hotkey → autostart).
- **About / Updates** — version, publisher (Mubaidin), opt-in update check.

All update checks and the LLM cleanup hook are **off by default**; with both
disabled, LocalFlow makes no network calls (cached models load offline).

## Building the installer

Prerequisites:
- The runtime venv with `requirements.txt` installed.
- Build deps: `pip install -r requirements-build.txt` (PyInstaller).
- **Inno Setup 6** installed (provides `ISCC.exe`):
  https://jrsoftware.org/isdl.php

Then:

```bat
build\build.bat
```

This generates placeholder assets, freezes the app with PyInstaller (one-folder,
windowed) into `build_dist\LocalFlow\`, and produces
`build\Output\LocalFlow-Setup-<version>.exe`. The version comes from the
`VERSION` file. Model weights are **not** bundled — they download on first run.

## Installing & uninstalling

- Run `LocalFlow-Setup-<version>.exe` — installs **per-user, no admin**, adds a
  Start-Menu shortcut, and (optional tasks) a desktop shortcut and run-at-login.
- Uninstall from **Settings → Apps**; you’ll be asked whether to also delete
  your settings, history, and downloaded models.
- **SmartScreen:** the unsigned installer may show an “unknown publisher”
  warning — choose *More info → Run anyway*. To remove this, sign the exe/
  installer with a code-signing certificate (`signtool sign /fd SHA256 …`).
- **Admin:** injecting into *elevated* windows requires running LocalFlow as
  administrator (set the shortcut’s “Run as administrator” flag). Normal apps
  need no admin.

## Single instance

Launching a second time focuses the already-running instance’s Settings and
exits, via a named mutex.

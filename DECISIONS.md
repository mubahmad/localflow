# DECISIONS

Per spec §15, every design decision was pre-specified. This file records only
the small gaps filled by choosing "the option closest to this document." No new
dependencies or flows were introduced.

- **Live config reload scope.** `Reload config` (tray) re-reads `config.yaml`
  and applies `cleanup`, `injection`, and `ui` immediately. `transcription`
  (device/model/compute_type) and `activation` (hotkey bindings) are NOT
  hot-swapped because the model is loaded once at startup (§6 transcriber) and
  the hotkey listener is registered once; changing them requires a restart.
  This keeps the loaded model untouched, matching the "construct once" rule.

- **`max_recording_seconds` auto-stop.** The audio callback detects the cap and
  signals the controller via a callback (`_on_max_reached`) on a short-lived
  thread so the audio thread stays snappy (§7). The controller then runs the
  normal stop transition under the state lock.

- **Filler removal re-spacing.** After whole-word filler removal, leftover
  double spaces and spaces-before-punctuation are collapsed. This is a
  formatting cleanup only; it adds/removes no words and never appends a trailing
  period (§6 cleaner).

- **Overlay HWND for ex-styles.** `GetParent(winfo_id())` is used to reach the
  top-level window handle for `WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW`, falling
  back to `winfo_id()` if needed (§8.6).

- **CUDA detection robustness + DLL discovery.** The original `auto` probe only
  constructed a model on `cuda`, which can succeed even when the cuBLAS runtime
  needed for inference is absent (observed on this machine: construction OK,
  inference raised "cublas64_12.dll not found"). The probe now runs a tiny real
  inference so `auto` falls back to CPU only when GPU inference genuinely works.
  The cuBLAS/cuDNN runtime is provided via optional `requirements-gpu.txt`
  wheels, and `localflow/cuda_paths.py` registers their `bin/` directories with
  `os.add_dll_directory` before faster-whisper imports. This satisfies the spec
  §10 "install the cuBLAS/cuDNN runtime libraries" prerequisite without changing
  the documented base dependency list (kept in `requirements.txt`).

- **Activation key combo.** Left exactly as the single open knob in
  `config.yaml` (§9), unchanged: `toggle` mode, `ctrl+alt+space`.

## v2 (packaging + full UI)

- **Overlay stays a tk.Toplevel, not CTkToplevel.** Spec §3.8 lists the overlay
  among CTkToplevels but also mandates keeping the WS_EX_NOACTIVATE ctypes
  treatment and a custom canvas (VU meter/spinner). A plain `tk.Toplevel`+Canvas
  under the shared CTk root preserves the non-activating behavior and custom
  drawing most directly, so the overlay uses that while all other windows are
  customtkinter. Closest-to-spec choice; noted here.

- **Config save loses comments.** First-run still writes the fully commented
  default. Once the Settings UI saves, `yaml.safe_dump` rewrites without
  comments (PyYAML can't round-trip comments without a new dependency, which
  §11/§13 forbid). Acceptable per "no new dependencies."

- **Tray submenu contents are built at startup.** pystray refreshes dynamic
  item *properties* (checked/text/enabled) on `update_menu`, but not the *set*
  of submenu items. The microphone/model lists therefore reflect the devices/
  downloaded models present when the menu was built; they refresh on restart or
  Reload config. Live switching of the *selected* mic/model works immediately.

- **pystray action arity.** pystray only accepts action callables with 0–2
  params; the usual `lambda ..., x=val` default-binding trick pushes arity to 3
  and is rejected. Per-item closures are created via factory methods instead.

- **GPU support in the frozen build.** The packaged exe bundles the NVIDIA
  cuBLAS/cuDNN/nvrtc runtime DLLs (`build/LocalFlow.spec` collects
  `nvidia/**/bin/*.dll` into the app root) so the frozen ctranslate2 can run on
  CUDA; `cuda_paths.register_cuda_dll_dirs()` adds the frozen dir to the DLL
  search path. Selecting `cuda` (or `auto`) in the Transcription tab and
  clicking "Apply (device + model)" reloads the transcriber on the GPU. The
  `Transcriber` also resolves leftover `auto` device/compute values itself, so
  live device switches from the UI work without going through config resolution.

- **Windowed build has no stdio.** A `--noconsole` PyInstaller app sets
  `sys.stdout`/`sys.stderr` to `None`, so anything that writes to them
  (huggingface/tqdm download progress, logging's StreamHandler) raised
  `'NoneType' object has no attribute 'write'` — which silently broke every
  model download in the packaged app and masked CUDA detection. `run_localflow.py`
  now installs a no-op stream for any `None` std stream and sets
  `HF_HUB_DISABLE_PROGRESS_BARS=1` before importing anything.

- **Models are downloaded as real files, not the HF symlink cache.** The
  PyInstaller-bundled ctranslate2 cannot open huggingface's symlinked
  `model.bin` ("Unable to open file 'model.bin'"), even though the same
  ctranslate2 opens it fine when run from source. Confirmed by realizing the
  symlinks to real copies — the frozen exe then loads. So `transcriber.py`
  downloads each model via `snapshot_download(local_dir=…)` into
  `%LOCALAPPDATA%\LocalFlow\models\real\<name>` (real files), realizes any stray
  symlinks, and loads `WhisperModel` from that path. The CUDA probe uses the
  same real-file path. The older symlink cache dirs (`models--Systran--…`) are
  now unused and can be deleted to reclaim space.

- **Cached-model loads are offline.** faster-whisper issues HF validation
  requests even for cached models. To honor "no network by default" (§1, §12),
  the transcriber passes `local_files_only=True` whenever the model is already
  in the cache; only a genuine first-time download touches the network.

- **Startup blocks on model load.** `__main__` builds the transcriber on a
  worker thread but joins it before entering mainloop, with the overlay showing
  "Loading model…". This keeps wiring simple and matches §6's "construct once at
  startup"; if load fails the app stays alive so Settings can fix it.

- **Dev note (not a code decision): Microsoft Store Python virtualizes paths.**
  When the venv is built on the Store build of Python 3.11, `%APPDATA%` /
  `%LOCALAPPDATA%` writes are redirected into the package LocalCache. This is
  transparent to the app and does not occur for the PyInstaller-frozen exe. Use
  a python.org 3.11 for development if you want un-virtualized data paths.

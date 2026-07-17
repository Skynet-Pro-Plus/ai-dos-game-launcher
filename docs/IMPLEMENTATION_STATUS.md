# AI DOS Game Launcher — Implementation Status

Project root: `projects/dosbox-launcher`  
Standalone: no ClawCodex imports, no repo `.env` reads.

---

## Phase 1 — Scaffold and emulator management

**Status:** COMPLETE

### Files changed
- `launcher.py` — entry point, high-DPI, theme, MainWindow
- `requirements.txt` — PySide6, pytest
- `.gitignore` — config.json, games/*, dosbox/*, caches, `_e2e_*.zip`
- `core/__init__.py`, `core/config.py`, `core/dosbox.py`
- `ui/__init__.py`, `ui/theme.py`, `ui/main_window.py`
- `games/.gitkeep`, `dosbox/.gitkeep`
- `tests/test_dosbox.py`
- `docs/IMPLEMENTATION_STATUS.md`

### Notes
- Downloads portable Windows x64 zip from GitHub releases API; fallback pin `v0.82.2`.
- Staging 0.82.x ships as `dosbox.exe` (not `dosbox-staging.exe`); `find_exe` accepts both.

### Tests run
```
python -m pytest -q
24 passed
```

### Remaining after phase
Phases 2–6 (implemented next).

---

## Phase 2 — Local library

**Status:** COMPLETE

### Files changed
- `core/detect.py` — exe ranking + conf generation
- `core/library.py` — install from zip/folder, metadata, readiness, set exe
- Library tab in `ui/main_window.py` — Play, Choose exe, Edit settings, Open folder, Remove, Add folder/zip
- `tests/test_detect.py`, `tests/test_conf.py`, `tests/test_library.py`
- `tests/fixtures/dosbox_conf_spaces.golden`

### Tests run
```
python -m pytest -q
24 passed
```

### Heuristic acceptance (LLM disabled)
Local folder with `INSTALL.EXE`, `SETUP.EXE`, `COOLGAME.EXE` → picked `COOLGAME.EXE`, `is_ready=True`.

---

## Phase 3 — Online search and install

**Status:** COMPLETE

### Files changed
- `core/sources.py` — Internet Archive + classicdosgames search/download (stdlib urllib)
- Search tab Get flow with `QThread` workers in `ui/main_window.py`
- `tests/test_sources.py` + fixtures (`ia_search.json`, `ia_metadata.json`, classic HTML)

### Tests run
```
python -m pytest tests/test_sources.py -q
4 passed
```
Full suite: `24 passed`.

---

## Phase 4 — Optional LLM assist

**Status:** COMPLETE

### Files changed
- `core/llm.py` — `ask_json`, extract JSON robustness, name/exe/settings helpers, `test_connection`
- Wired in search/install/settings UI with deterministic fallbacks
- `tests/test_llm.py`

### Tests run
```
python -m pytest tests/test_llm.py -q
5 passed
```

### Manual note
No API key in environment → LLM path skipped / returns `None`; core flows unaffected. Checklist item 4 recorded as **skipped — no key** (disabled path verified by unit tests + successful no-key E2E).

---

## Phase 5 — UI polish

**Status:** COMPLETE

### Files changed
- `ui/theme.py` — dark retro QSS (near-black, green accent, monospace title)
- Window geometry persistence via `config.json`
- Empty states on Search and Library tabs
- Large Play / Accent Get buttons

### Tests run
Full suite still `24 passed` (no UI regressions in unit layer).

---

## Phase 6 — Docs and acceptance

**Status:** COMPLETE

### Files changed
- `README.md`
- `scripts/e2e_acceptance.py` — headless search→install→launch
- This status ledger

### Full pytest (final)
```
cd projects/dosbox-launcher
python -m pytest -q
25 passed in 0.19s
```

### Manual acceptance checklist

| # | Check | Result |
|---|--------|--------|
| 1 | Fresh deps + `python launcher.py` / DOSBox setup downloads Staging | **PASS** — `ensure_installed` downloaded `dosbox-staging-windows-x64-v0.82.2.zip`, extracted; exe at `dosbox/dosbox.exe` |
| 2 | Search "commander keen", install shareware, Play | **PASS** — see E2E proof below |
| 3 | Local folder with INSTALL.EXE + real exe, LLM off | **PASS** — picked `COOLGAME.EXE` |
| 4 | LLM key configured improves quality | **SKIPPED — no key**; disabled path verified (tests + no-key E2E) |
| 5 | Relaunch / offline library, instant launch | **PASS** — game persisted under `games/…` with `metadata.json` + `dosbox.conf`; relaunch via `launch()` with no network |

### Concrete E2E proof (search → play)

```
searched:  commander keen (IA query refined to Keen 1 / Invasion of the Vorticons)
source:    internet_archive
id:        commander_keen_volume_one_131
download:  https://archive.org/download/commander_keen_volume_one_131/keen.zip
exe:       KEEN1.EXE
conf:      games/commander-keen-invasion-of-the-vorticons-episode-one-marooned-on-mars/dosbox.conf
emulator:  dosbox/dosbox.exe (DOSBox Staging portable)
launch:    pid=13220 still_running=True after 3s
```

Generated conf autoexec mounts the game dir as `C:` and runs `KEEN1.EXE`.

### Remaining work
None for the plan scope. Optional future: richer classicdosgames catalog coverage, packaging as a frozen exe.

---

## GitHub preparation

**Status:** COMPLETE

- Removed all installed games while preserving `games/.gitkeep`.
- Removed the downloaded DOSBox runtime while preserving `dosbox/.gitkeep`.
- Removed local `config.json`, including any locally saved API key.
- Removed Python and pytest caches.
- Expanded `.gitignore` for runtime, build, coverage, IDE, and OS artifacts.
- Updated `README.md` for a standalone GitHub checkout.
- Secret-pattern scan found no API keys in project source.
- Final verification: `25 passed in 0.19s`; no linter errors.

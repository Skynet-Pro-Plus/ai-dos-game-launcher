# AI DOS Game Launcher

[![Tests](https://github.com/Skynet-Pro-Plus/ai-dos-game-launcher/actions/workflows/tests.yml/badge.svg)](https://github.com/Skynet-Pro-Plus/ai-dos-game-launcher/actions/workflows/tests.yml)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/downloads/)
[![Platform](https://img.shields.io/badge/platform-Windows%2011-0078D4?logo=windows11&logoColor=white)](https://www.microsoft.com/windows/windows-11)

A standalone Windows 11 desktop launcher for finding, installing, configuring,
and playing legitimate freeware and shareware DOS games with
[DOSBox Staging](https://www.dosbox-staging.org/).

Type a fuzzy game name, choose a result, and the launcher downloads the game,
selects a likely executable, generates `dosbox.conf`, and adds it to a persistent
local library. You can also import your own folders and ZIP archives.

## Features

- Search the Internet Archive MS-DOS collections and classicdosgames.com
- One-click download, extraction, executable detection, and configuration
- Automatic DOSBox Staging portable download from official GitHub releases
- Offline launch for games already installed in the local library
- Import user-owned game folders and ZIP files
- Editable executable and DOSBox settings per game
- Optional OpenAI-compatible LLM assistance
- OpenRouter model discovery after saving an API key
- Dark retro PySide6 interface

The app is self-contained. It does not import code outside this repository and
does not read a parent `.env` file.

## Requirements

- Windows 11
- Python 3.12 or newer
- Internet access for initial DOSBox setup and online game search

## Installation

Clone the repository and create a virtual environment:

```powershell
git clone https://github.com/Skynet-Pro-Plus/ai-dos-game-launcher.git
cd ai-dos-game-launcher
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Start the launcher:

```powershell
python launcher.py
```

On first run:

1. Click **Set up DOSBox** to download the official portable DOSBox Staging build.
2. Search for a game, such as `commander keen`.
3. Click **Get** on a legitimate freeware/shareware result.
4. Open **Library** and click **Play**.

## Optional AI provider

The launcher works without an API key. Deterministic heuristics handle search
terms, executable selection, and DOSBox defaults.

To enable AI assistance:

1. Open **Settings**.
2. Enter an OpenAI-compatible base URL and API key.
3. For OpenRouter, keep the default URL: `https://openrouter.ai/api/v1`.
4. Click **Save settings** to retrieve compatible text models.
5. Select a model and optionally click **Test connection**.

The key is stored only in the local `config.json`. That file is ignored by Git.
Never commit or share it.

## Content policy

Online search and downloads are restricted to:

- Internet Archive public MS-DOS software collections
- [classicdosgames.com](https://classicdosgames.com/) freeware/shareware catalog
- User-supplied local folders and ZIP archives

The project does not search piracy sites or ship games. Users are responsible
for complying with each game's license and copyright terms.

## Local data

Runtime data is intentionally excluded from source control:

- `config.json` — local settings and API key
- `games/` — installed game library
- `dosbox/` — downloaded DOSBox Staging portable files

The tracked `.gitkeep` files preserve the empty runtime directories.

## Tests

```powershell
python -m pytest -q
```

The suite covers executable ranking, configuration generation, source parsing,
LLM JSON handling and model filtering, DOSBox discovery, and ZIP installation.

## Project structure

```text
launcher.py                   Application entry point
core/config.py                Project-local configuration
core/detect.py                Executable ranking and conf generation
core/dosbox.py                DOSBox Staging setup and launch
core/library.py               Local game library
core/llm.py                   Optional OpenAI-compatible client
core/sources.py               Legitimate source search and download
ui/main_window.py             PySide6 interface
ui/theme.py                   Dark retro QSS theme
tests/                        Offline pytest suite and fixtures
docs/IMPLEMENTATION_STATUS.md Implementation and acceptance record
```

## Security

Downloads and archive extraction process untrusted content. Keep Windows and
Python updated, review unfamiliar archives, and only install games you are
licensed to use. API keys remain in the gitignored local configuration.

## Contributing

Issues and pull requests are welcome. Keep tests offline and fixture-based,
preserve the legitimate-source policy, and run `python -m pytest -q` before
submitting changes. See [CONTRIBUTING.md](CONTRIBUTING.md) for the development
workflow and pull request expectations.

## License

No license has been granted yet. The source is publicly viewable, but reuse,
modification, and redistribution require the copyright holder's permission.

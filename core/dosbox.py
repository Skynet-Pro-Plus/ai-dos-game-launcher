"""Locate, auto-download, and launch DOSBox Staging (portable Windows build)."""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

USER_AGENT = "AI-DOS-Game-Launcher/1.0 (+https://github.com/dosbox-staging/dosbox-staging)"
GITHUB_LATEST = (
    "https://api.github.com/repos/dosbox-staging/dosbox-staging/releases/latest"
)
FALLBACK_RELEASE_TAG = "v0.82.2"
FALLBACK_ASSET_NAME = "dosbox-staging-windows-x64-v0.82.2.zip"
FALLBACK_DOWNLOAD_URL = (
    "https://github.com/dosbox-staging/dosbox-staging/releases/download/"
    f"{FALLBACK_RELEASE_TAG}/{FALLBACK_ASSET_NAME}"
)

ProgressCb = Callable[[str, int], None]


# Portable Staging builds historically used dosbox-staging.exe; 0.82.x
# Windows zips ship as dosbox.exe (still DOSBox Staging).
_EXE_NAMES = ("dosbox-staging.exe", "dosbox.exe")


def find_exe(root: Path | str) -> Path | None:
    """Return path to the DOSBox Staging executable under root, or None."""
    root_path = Path(root)
    if not root_path.exists():
        return None
    for name in _EXE_NAMES:
        direct = root_path / name
        if direct.is_file():
            return direct
    for name in _EXE_NAMES:
        matches = sorted(root_path.rglob(name))
        # Prefer non-debugger builds
        matches = [m for m in matches if "debugger" not in m.name.lower()]
        if matches:
            return matches[0]
    return None


def ensure_installed(
    dosbox_root: Path | str,
    progress_cb: ProgressCb | None = None,
) -> Path:
    """
    Ensure DOSBox Staging portable is installed under dosbox_root.
    Downloads from GitHub releases if missing. Returns path to the exe.
    """
    root = Path(dosbox_root)
    root.mkdir(parents=True, exist_ok=True)

    existing = find_exe(root)
    if existing is not None:
        _progress(progress_cb, f"DOSBox Staging ready: {existing.name}", 100)
        return existing

    _progress(progress_cb, "Fetching latest DOSBox Staging release…", 5)
    zip_path: Path | None = None
    try:
        asset_url, asset_name = _resolve_windows_zip_asset()
        _progress(progress_cb, f"Downloading {asset_name}…", 10)
        zip_path = _download_file(asset_url, root / asset_name, progress_cb)
    except Exception as first_err:
        _progress(
            progress_cb,
            f"Latest release failed ({first_err}); trying fallback {FALLBACK_RELEASE_TAG}…",
            15,
        )
        try:
            zip_path = _download_file(
                FALLBACK_DOWNLOAD_URL,
                root / FALLBACK_ASSET_NAME,
                progress_cb,
            )
        except Exception as fallback_err:
            raise RuntimeError(
                "Could not download DOSBox Staging. "
                f"Latest error: {first_err}. Fallback error: {fallback_err}"
            ) from fallback_err

    assert zip_path is not None
    _progress(progress_cb, "Extracting portable build…", 85)
    _extract_zip(zip_path, root)
    try:
        zip_path.unlink(missing_ok=True)
    except OSError:
        pass

    exe = find_exe(root)
    if exe is None:
        raise RuntimeError(
            "DOSBox Staging zip extracted but no dosbox-staging.exe / dosbox.exe "
            f"was found. Checked under: {root}"
        )
    _progress(progress_cb, f"Installed: {exe}", 100)
    return exe


def launch(
    dosbox_exe: Path | str,
    game_dir: Path | str,
    conf_path: Path | str,
) -> subprocess.Popen:
    """Launch DOSBox Staging with a conf file. Window must remain visible."""
    exe = Path(dosbox_exe)
    game = Path(game_dir)
    conf = Path(conf_path)
    if not exe.is_file():
        raise FileNotFoundError(f"DOSBox Staging not found: {exe}")
    if not conf.is_file():
        raise FileNotFoundError(f"Config not found: {conf}")
    if not game.is_dir():
        raise FileNotFoundError(f"Game directory not found: {game}")

    # Do NOT set CREATE_NO_WINDOW — DOSBox needs its window.
    return subprocess.Popen(
        [str(exe), "-conf", str(conf)],
        cwd=str(game),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _resolve_windows_zip_asset() -> tuple[str, str]:
    data = _http_json(GITHUB_LATEST)
    assets = data.get("assets") or []
    for asset in assets:
        name = str(asset.get("name") or "")
        url = str(asset.get("browser_download_url") or "")
        if not name or not url:
            continue
        lower = name.lower()
        if "windows" not in lower or "x64" not in lower:
            continue
        if not lower.endswith(".zip"):
            continue
        if "setup" in lower:
            continue
        return url, name
    raise RuntimeError(
        "No Windows x64 portable zip found in the latest DOSBox Staging release."
    )


def _download_file(
    url: str,
    dest: Path,
    progress_cb: ProgressCb | None,
) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(req, timeout=120) as resp:
        total = int(resp.headers.get("Content-Length") or 0)
        tmp = dest.with_suffix(dest.suffix + ".partial")
        read = 0
        chunk = 256 * 1024
        with tmp.open("wb") as out:
            while True:
                buf = resp.read(chunk)
                if not buf:
                    break
                out.write(buf)
                read += len(buf)
                if total > 0:
                    pct = 10 + int(70 * (read / total))
                    _progress(progress_cb, f"Downloaded {read // (1024 * 1024)} MB…", pct)
                else:
                    _progress(progress_cb, f"Downloaded {read // (1024 * 1024)} MB…", 40)
        tmp.replace(dest)
    return dest


def _extract_zip(zip_path: Path, dest_root: Path) -> None:
    dest_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="dosbox_extract_") as tmp:
        tmp_path = Path(tmp)
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(tmp_path)
        # Portable zips usually contain a single top-level folder.
        children = [p for p in tmp_path.iterdir()]
        if len(children) == 1 and children[0].is_dir():
            src = children[0]
        else:
            src = tmp_path
        for item in src.iterdir():
            target = dest_root / item.name
            if target.exists():
                if target.is_dir():
                    shutil.rmtree(target)
                else:
                    target.unlink()
            shutil.move(str(item), str(target))


def _http_json(url: str) -> dict:
    req = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"})
    try:
        with urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except HTTPError as exc:
        raise RuntimeError(f"GitHub API HTTP {exc.code}") from exc
    except URLError as exc:
        raise RuntimeError(f"Network error contacting GitHub: {exc.reason}") from exc


def _progress(cb: ProgressCb | None, message: str, percent: int) -> None:
    if cb is not None:
        cb(message, max(0, min(100, percent)))

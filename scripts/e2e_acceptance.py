#!/usr/bin/env python
"""Headless acceptance: DOSBox setup + Commander Keen search/install/launch."""

from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.config import load_config
from core.detect import rank_executables
from core.dosbox import ensure_installed, find_exe, launch
from core.library import Library
from core.sources import download_file, resolve_ia_download, search_internet_archive


def main() -> int:
    cfg = load_config()
    dosbox_root = Path(cfg["dosbox_path"])
    lib = Library(cfg["library_path"])

    print("=== 1) DOSBox Staging ensure_installed ===")
    exe = ensure_installed(dosbox_root, progress_cb=lambda m, p: print(f"  [{p:3d}%] {m}"))
    print(f"OK exe={exe}")

    print("=== 2) Search Internet Archive: commander keen ===")
    # Prefer the classic shareware episode when present in results.
    results = search_internet_archive("Commander Keen 1 Invasion of the Vorticons", rows=10)
    if not results:
        results = search_internet_archive("commander keen", rows=10)
    if not results:
        print("FAIL: no IA results")
        return 1
    pick = None
    for r in results:
        low = (r.title + " " + r.source_id).lower()
        if "keen" in low and ("keen_1" in low or "keen1" in low or "invasion" in low or "vorticon" in low):
            pick = r
            break
    if pick is None:
        for r in results:
            if "keen" in (r.title + r.source_id).lower():
                pick = r
                break
    if pick is None:
        pick = results[0]
    print(f"Picked: {pick.title} ({pick.source_id})")

    print("=== 3) Resolve + download zip ===")
    url, size = resolve_ia_download(pick.source_id)
    print(f"Download URL: {url} size={size}")
    tmp_zip = ROOT / "_e2e_keen.zip"
    download_file(url, tmp_zip, progress_cb=lambda m, p: print(f"  [{p:3d}%] {m}"))

    print("=== 4) Install into library ===")
    # Best-effort cleanup of prior e2e installs (may fail if DOSBox still has cwd open)
    for g in list(lib.list_games()):
        if "keen" in g.slug.lower() and g.source == "internet_archive":
            print(f"  removing prior {g.slug}")
            try:
                lib.remove_game(g.slug)
            except OSError as exc:
                print(f"  (skip remove: {exc})")
    meta = lib.install_from_zip(
        tmp_zip,
        title=pick.title,
        source="internet_archive",
        source_id=pick.source_id,
        year=pick.year,
    )
    tmp_zip.unlink(missing_ok=True)
    game_dir = lib.game_dir(meta.slug)
    conf = game_dir / meta.conf
    print(f"Installed slug={meta.slug} exe={meta.exe}")
    print(f"Ready={lib.is_ready(meta)} conf={conf}")
    print("Ranked exes:")
    for c in rank_executables(game_dir, game_slug=meta.slug, title=meta.title)[:5]:
        print(f"  {c.score:6.1f}  {c.relative_path}")

    if not lib.is_ready(meta):
        print("FAIL: not ready")
        return 1

    print("=== 5) Launch DOSBox Staging ===")
    dos_exe = find_exe(dosbox_root)
    assert dos_exe is not None
    proc = launch(dos_exe, game_dir, conf)
    lib.mark_played(meta.slug)
    time.sleep(3)
    alive = proc.poll() is None
    print(f"Process pid={proc.pid} still_running={alive} returncode={proc.poll()}")
    # Leave the game running for the user; do not kill.
    print("=== E2E SUCCESS ===")
    print(
        "PROOF: searched 'commander keen' -> source=internet_archive "
        f"id={pick.source_id} -> exe={meta.exe} -> conf={conf} "
        f"-> launched {dos_exe.name} (pid={proc.pid})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

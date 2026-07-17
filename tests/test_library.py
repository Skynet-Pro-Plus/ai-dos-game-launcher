from __future__ import annotations

import json
import zipfile
from pathlib import Path

from core.library import Library


def _make_game_zip(path: Path) -> None:
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("INSTALL.EXE", b"I" * 40_000)
        zf.writestr("KEEN1.EXE", b"K" * 120_000)
        zf.writestr("README.TXT", b"hello")


def test_install_from_zip_and_metadata_roundtrip(tmp_path: Path) -> None:
    lib = Library(tmp_path / "games")
    zpath = tmp_path / "keen.zip"
    _make_game_zip(zpath)

    meta = lib.install_from_zip(
        zpath,
        title="Commander Keen",
        source="local",
    )
    assert meta.slug.startswith("commander-keen")
    assert lib.is_ready(meta)
    assert Path(meta.exe).name.upper() == "KEEN1.EXE"

    game_dir = lib.game_dir(meta.slug)
    assert (game_dir / "dosbox.conf").is_file()
    assert (game_dir / "metadata.json").is_file()

    loaded = lib.load_metadata(game_dir)
    assert loaded.title == "Commander Keen"
    assert loaded.exe.upper().endswith("KEEN1.EXE")

    # round-trip save
    loaded.notes = "shareware"
    lib.save_metadata(game_dir, loaded)
    again = json.loads((game_dir / "metadata.json").read_text(encoding="utf-8"))
    assert again["notes"] == "shareware"


def test_install_from_folder(tmp_path: Path) -> None:
    src = tmp_path / "srcgame"
    src.mkdir()
    (src / "INSTALL.EXE").write_bytes(b"I" * 30_000)
    (src / "COOL.EXE").write_bytes(b"C" * 90_000)

    lib = Library(tmp_path / "games")
    meta = lib.install_from_folder(src, title="Cool Game")
    assert Path(meta.exe).name.upper() == "COOL.EXE"
    assert lib.is_ready(meta)


def test_set_exe_rewrites_conf(tmp_path: Path) -> None:
    lib = Library(tmp_path / "games")
    src = tmp_path / "g"
    src.mkdir()
    (src / "A.EXE").write_bytes(b"A" * 80_000)
    (src / "B.EXE").write_bytes(b"B" * 80_000)
    meta = lib.install_from_folder(src, title="AB Game")
    lib.set_exe(meta.slug, "B.EXE")
    conf = (lib.game_dir(meta.slug) / "dosbox.conf").read_text(encoding="utf-8")
    assert "B.EXE" in conf

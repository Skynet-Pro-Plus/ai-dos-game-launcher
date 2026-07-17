from __future__ import annotations

from pathlib import Path

import pytest

from core.detect import pick_executable, rank_executables


def _touch(path: Path, size: int = 50_000) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"X" * size)


@pytest.fixture
def keen_tree(tmp_path: Path) -> Path:
    _touch(tmp_path / "KEEN1.EXE", 120_000)
    _touch(tmp_path / "INSTALL.EXE", 40_000)
    _touch(tmp_path / "SETUP.EXE", 30_000)
    _touch(tmp_path / "README.TXT", 2000)  # not an exe
    return tmp_path


def test_keen_style_prefers_game_exe(keen_tree: Path) -> None:
    ranked = rank_executables(keen_tree, game_slug="commander-keen", title="Commander Keen")
    assert ranked
    assert ranked[0].relative_path.upper() == "KEEN1.EXE"
    top = pick_executable(keen_tree, game_slug="commander-keen", title="Commander Keen")
    assert top and top.upper() == "KEEN1.EXE"


def test_install_exe_deprioritized(tmp_path: Path) -> None:
    _touch(tmp_path / "INSTALL.EXE", 80_000)
    _touch(tmp_path / "GAME.EXE", 80_000)
    pick = pick_executable(tmp_path, title="Cool Game")
    assert pick and Path(pick).name.upper() == "GAME.EXE"


def test_bat_wrapper_still_ranked(tmp_path: Path) -> None:
    _touch(tmp_path / "PLAY.BAT", 200)
    _touch(tmp_path / "GAME.EXE", 90_000)
    ranked = rank_executables(tmp_path, title="Game")
    names = [c.relative_path.upper() for c in ranked]
    assert "GAME.EXE" in names
    assert names[0] == "GAME.EXE"


def test_nested_prefers_shallow_when_names_equal(tmp_path: Path) -> None:
    _touch(tmp_path / "DEEP" / "NEST" / "GAME.EXE", 90_000)
    _touch(tmp_path / "GAME.EXE", 90_000)
    pick = pick_executable(tmp_path, title="Game")
    assert pick == "GAME.EXE"


def test_tiny_files_penalized(tmp_path: Path) -> None:
    _touch(tmp_path / "TINY.EXE", 500)
    _touch(tmp_path / "REAL.EXE", 100_000)
    pick = pick_executable(tmp_path, title="Real")
    assert pick and Path(pick).name.upper() == "REAL.EXE"

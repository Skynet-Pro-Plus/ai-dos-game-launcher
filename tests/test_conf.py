from __future__ import annotations

from pathlib import Path

from core.detect import generate_conf, write_conf

FIXTURES = Path(__file__).parent / "fixtures"


def test_conf_basic_golden(tmp_path: Path) -> None:
    game_dir = tmp_path / "keen"
    game_dir.mkdir()
    text = generate_conf(game_dir, "KEEN1.EXE")
    assert "[autoexec]" in text
    assert "cycles=auto" in text
    assert "fullscreen=false" in text
    assert "KEEN1.EXE" in text
    assert "mount C " in text
    assert "C:" in text


def test_conf_nested_exe_and_spaces(tmp_path: Path) -> None:
    game_dir = tmp_path / "My Cool Game"
    game_dir.mkdir()
    text = generate_conf(game_dir, "BIN/PLAY.EXE", cycles="max")
    assert 'mount C "' in text
    assert "My Cool Game" in text
    assert "cd BIN" in text or "cd BIN".lower() in text.lower()
    assert text.strip().endswith("PLAY.EXE") or "PLAY.EXE" in text.splitlines()[-2:]
    assert "cycles=max" in text


def test_conf_golden_file_spaces(tmp_path: Path) -> None:
    game_dir = tmp_path / "Space Game"
    (game_dir / "subdir").mkdir(parents=True)
    conf_path = write_conf(game_dir, "subdir/GAME.EXE")
    content = conf_path.read_text(encoding="utf-8")
    golden = (FIXTURES / "dosbox_conf_spaces.golden").read_text(encoding="utf-8")
    # Normalize mount path line — absolute path differs per machine
    def normalize(s: str) -> str:
        lines = []
        for line in s.splitlines():
            if line.startswith("mount C "):
                lines.append('mount C "<GAME_DIR>"')
            else:
                lines.append(line)
        return "\n".join(lines).strip() + "\n"

    assert normalize(content) == normalize(golden)


def test_conf_machine_override(tmp_path: Path) -> None:
    text = generate_conf(tmp_path, "A.EXE", machine="svga_s3", sound_notes="sb16")
    assert "machine=svga_s3" in text
    assert "sb16" in text

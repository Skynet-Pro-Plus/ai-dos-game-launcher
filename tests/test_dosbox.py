from __future__ import annotations

from pathlib import Path

from core.dosbox import find_exe


def test_find_exe_missing(tmp_path: Path) -> None:
    assert find_exe(tmp_path) is None


def test_find_exe_nested(tmp_path: Path) -> None:
    nested = tmp_path / "dosbox-staging-windows-x64" / "dosbox-staging.exe"
    nested.parent.mkdir(parents=True)
    nested.write_bytes(b"MZ")
    found = find_exe(tmp_path)
    assert found == nested


def test_find_exe_dosbox_exe_name(tmp_path: Path) -> None:
    """Staging 0.82.x portable zip uses dosbox.exe."""
    exe = tmp_path / "dosbox.exe"
    exe.write_bytes(b"MZ")
    (tmp_path / "dosbox_with_debugger.exe").write_bytes(b"MZ")
    found = find_exe(tmp_path)
    assert found == exe

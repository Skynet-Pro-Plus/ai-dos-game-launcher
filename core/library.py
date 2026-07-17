"""Local games library: install, metadata, readiness checks."""

from __future__ import annotations

import json
import shutil
import zipfile
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from core.detect import pick_executable, slugify, write_conf


@dataclass
class GameMeta:
    title: str
    slug: str
    source: str = "local"
    source_id: str = ""
    exe: str = ""
    conf: str = "dosbox.conf"
    year: str = ""
    notes: str = ""
    last_played: str = ""
    installed_at: str = ""
    conf_overrides: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> GameMeta:
        known = {f.name for f in cls.__dataclass_fields__.values()}  # type: ignore[attr-defined]
        filtered = {k: v for k, v in data.items() if k in known}
        if "conf_overrides" not in filtered or filtered["conf_overrides"] is None:
            filtered["conf_overrides"] = {}
        return cls(**filtered)


class Library:
    def __init__(self, root: Path | str) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def list_games(self) -> list[GameMeta]:
        games: list[GameMeta] = []
        if not self.root.exists():
            return games
        for child in sorted(self.root.iterdir(), key=lambda p: p.name.lower()):
            if not child.is_dir():
                continue
            meta_path = child / "metadata.json"
            if not meta_path.is_file():
                continue
            try:
                meta = self.load_metadata(child)
            except (OSError, json.JSONDecodeError, TypeError, ValueError):
                continue
            games.append(meta)
        games.sort(key=lambda g: (g.last_played or "", g.title.lower()), reverse=True)
        return games

    def game_dir(self, slug: str) -> Path:
        return self.root / slug

    def load_metadata(self, game_dir: Path | str) -> GameMeta:
        path = Path(game_dir) / "metadata.json"
        with path.open("r", encoding="utf-8") as fh:
            return GameMeta.from_dict(json.load(fh))

    def save_metadata(self, game_dir: Path | str, meta: GameMeta) -> None:
        path = Path(game_dir) / "metadata.json"
        with path.open("w", encoding="utf-8") as fh:
            json.dump(meta.to_dict(), fh, indent=2)

    def is_ready(self, meta: GameMeta | Path | str) -> bool:
        if isinstance(meta, GameMeta):
            game_dir = self.game_dir(meta.slug)
            exe_rel = meta.exe
            conf_name = meta.conf or "dosbox.conf"
        else:
            game_dir = Path(meta)
            try:
                m = self.load_metadata(game_dir)
            except (OSError, json.JSONDecodeError, TypeError, ValueError):
                return False
            exe_rel = m.exe
            conf_name = m.conf or "dosbox.conf"
        if not exe_rel:
            return False
        exe_path = game_dir / Path(exe_rel.replace("\\", "/"))
        conf_path = game_dir / conf_name
        return exe_path.is_file() and conf_path.is_file()

    def unique_slug(self, title: str) -> str:
        base = slugify(title)
        candidate = base
        n = 2
        while (self.root / candidate).exists():
            candidate = f"{base}-{n}"
            n += 1
        return candidate

    def install_from_zip(
        self,
        zip_path: Path | str,
        title: str,
        *,
        source: str = "local",
        source_id: str = "",
        year: str = "",
        preferred_exe: str | None = None,
        conf_overrides: dict[str, Any] | None = None,
    ) -> GameMeta:
        zip_path = Path(zip_path)
        if not zip_path.is_file():
            raise FileNotFoundError(f"Zip not found: {zip_path}")
        slug = self.unique_slug(title)
        dest = self.game_dir(slug)
        dest.mkdir(parents=True, exist_ok=False)
        try:
            with zipfile.ZipFile(zip_path, "r") as zf:
                zf.extractall(dest)
            _unwrap_single_root(dest)
            return self._finalize_install(
                dest,
                title=title,
                slug=slug,
                source=source,
                source_id=source_id,
                year=year,
                preferred_exe=preferred_exe,
                conf_overrides=conf_overrides,
            )
        except Exception:
            if dest.exists():
                shutil.rmtree(dest, ignore_errors=True)
            raise

    def install_from_folder(
        self,
        folder: Path | str,
        title: str | None = None,
        *,
        source: str = "local",
        copy: bool = True,
        preferred_exe: str | None = None,
        conf_overrides: dict[str, Any] | None = None,
    ) -> GameMeta:
        folder = Path(folder)
        if not folder.is_dir():
            raise FileNotFoundError(f"Folder not found: {folder}")
        title = title or folder.name
        slug = self.unique_slug(title)
        dest = self.game_dir(slug)
        if copy:
            shutil.copytree(folder, dest)
        else:
            dest.mkdir(parents=True, exist_ok=False)
            for item in folder.iterdir():
                target = dest / item.name
                if item.is_dir():
                    shutil.copytree(item, target)
                else:
                    shutil.copy2(item, target)
        return self._finalize_install(
            dest,
            title=title,
            slug=slug,
            source=source,
            preferred_exe=preferred_exe,
            conf_overrides=conf_overrides,
        )

    def set_exe(self, slug: str, exe_relative: str) -> GameMeta:
        game_dir = self.game_dir(slug)
        meta = self.load_metadata(game_dir)
        exe_path = game_dir / Path(exe_relative.replace("\\", "/"))
        if not exe_path.is_file():
            raise FileNotFoundError(f"Executable not found: {exe_relative}")
        meta.exe = Path(exe_relative).as_posix()
        overrides = meta.conf_overrides or {}
        write_conf(
            game_dir,
            meta.exe,
            conf_name=meta.conf or "dosbox.conf",
            cycles=str(overrides.get("cycles", "auto")),
            machine=overrides.get("machine"),
            sound_notes=overrides.get("sound"),
        )
        self.save_metadata(game_dir, meta)
        return meta

    def apply_conf_overrides(self, slug: str, overrides: dict[str, Any]) -> GameMeta:
        game_dir = self.game_dir(slug)
        meta = self.load_metadata(game_dir)
        meta.conf_overrides = {**(meta.conf_overrides or {}), **overrides}
        if not meta.exe:
            raise RuntimeError("No executable selected for this game.")
        write_conf(
            game_dir,
            meta.exe,
            conf_name=meta.conf or "dosbox.conf",
            cycles=str(meta.conf_overrides.get("cycles", "auto")),
            machine=meta.conf_overrides.get("machine"),
            sound_notes=meta.conf_overrides.get("sound"),
        )
        self.save_metadata(game_dir, meta)
        return meta

    def mark_played(self, slug: str) -> GameMeta:
        game_dir = self.game_dir(slug)
        meta = self.load_metadata(game_dir)
        meta.last_played = _utc_now()
        self.save_metadata(game_dir, meta)
        return meta

    def remove_game(self, slug: str) -> None:
        dest = self.game_dir(slug)
        if dest.exists():
            shutil.rmtree(dest)

    def _finalize_install(
        self,
        dest: Path,
        *,
        title: str,
        slug: str,
        source: str,
        source_id: str = "",
        year: str = "",
        preferred_exe: str | None = None,
        conf_overrides: dict[str, Any] | None = None,
    ) -> GameMeta:
        overrides = conf_overrides or {}
        exe = preferred_exe or pick_executable(dest, game_slug=slug, title=title)
        if not exe:
            raise RuntimeError(
                f"No .EXE/.COM/.BAT found in '{title}'. "
                "Add the game files manually or choose a different archive."
            )
        write_conf(
            dest,
            exe,
            cycles=str(overrides.get("cycles", "auto")),
            machine=overrides.get("machine"),
            sound_notes=overrides.get("sound"),
        )
        meta = GameMeta(
            title=title,
            slug=slug,
            source=source,
            source_id=source_id,
            exe=Path(exe).as_posix(),
            conf="dosbox.conf",
            year=year or "",
            installed_at=_utc_now(),
            conf_overrides=overrides,
        )
        self.save_metadata(dest, meta)
        return meta


def _unwrap_single_root(dest: Path) -> None:
    """If zip extracted a single top-level folder, hoist its contents up."""
    children = [p for p in dest.iterdir() if p.name.lower() != "metadata.json"]
    if len(children) != 1 or not children[0].is_dir():
        return
    inner = children[0]
    # Avoid unwrapping if inner looks like a nested game with many siblings already handled
    for item in list(inner.iterdir()):
        target = dest / item.name
        if target.exists():
            continue
        shutil.move(str(item), str(target))
    try:
        inner.rmdir()
    except OSError:
        pass


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

"""Main window: Search, Library, Settings pages."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, QThread, Signal, QPoint, QSize
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from core.config import load_config, save_config
from core.detect import list_executables, rank_executables
from core.dosbox import ensure_installed, find_exe, launch
from core.library import Library
from core import llm as llm_mod
from core.sources import (
    SearchResult,
    download_file,
    resolve_classicdosgames_download,
    resolve_ia_download,
    search_all,
)


class Worker(QThread):
    progress = Signal(str, int)
    finished_ok = Signal(object)
    failed = Signal(str)

    def __init__(self, fn, parent=None) -> None:
        super().__init__(parent)
        self._fn = fn

    def run(self) -> None:
        try:
            result = self._fn(self._emit_progress)
            self.finished_ok.emit(result)
        except Exception as exc:  # noqa: BLE001 — UI gets readable message only
            self.failed.emit(str(exc) or exc.__class__.__name__)

    def _emit_progress(self, message: str, percent: int = 0) -> None:
        self.progress.emit(message, int(percent))


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("AI DOS Game Launcher")
        self.config = load_config()
        self.library = Library(self.config["library_path"])
        self._worker: Worker | None = None
        self._results: list[SearchResult] = []

        geo = self.config.get("window") or {}
        self.resize(int(geo.get("width", 1100)), int(geo.get("height", 720)))
        self.move(int(geo.get("x", 100)), int(geo.get("y", 100)))

        self._build_ui()
        self._refresh_dosbox_status()
        self._refresh_library()

    # ── UI construction ──────────────────────────────────────────────

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)

        header = QHBoxLayout()
        title = QLabel("AI DOS GAME LAUNCHER")
        title.setObjectName("TitleLabel")
        header.addWidget(title)
        header.addStretch(1)
        self.dosbox_status = QLabel("")
        header.addWidget(self.dosbox_status)
        self.setup_btn = QPushButton("Set up DOSBox")
        self.setup_btn.setObjectName("AccentButton")
        self.setup_btn.clicked.connect(self._on_setup_dosbox)
        header.addWidget(self.setup_btn)
        root.addLayout(header)

        sub = QLabel(
            "Search legitimate freeware/shareware · install to your library · play in DOSBox Staging"
        )
        sub.setObjectName("SubtitleLabel")
        root.addWidget(sub)

        self.tabs = QTabWidget()
        root.addWidget(self.tabs, 1)

        self.tabs.addTab(self._build_search_page(), "Search")
        self.tabs.addTab(self._build_library_page(), "Library")
        self.tabs.addTab(self._build_settings_page(), "Settings")

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setVisible(False)
        root.addWidget(self.progress)

        self.status = self.statusBar()
        self.status.showMessage("Ready")

    def _build_search_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)

        row = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText(
            "Type a fuzzy game name… e.g. commander keen"
        )
        self.search_edit.returnPressed.connect(self._on_search)
        row.addWidget(self.search_edit, 1)
        self.search_btn = QPushButton("Search")
        self.search_btn.setObjectName("AccentButton")
        self.search_btn.clicked.connect(self._on_search)
        row.addWidget(self.search_btn)
        layout.addLayout(row)

        self.search_empty = QLabel(
            "No games yet — search above or add your own folder from the Library tab."
        )
        self.search_empty.setObjectName("EmptyStateLabel")
        self.search_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.search_empty)

        self.results_list = QListWidget()
        self.results_list.setVisible(False)
        layout.addWidget(self.results_list, 1)
        return page

    def _build_library_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)

        toolbar = QHBoxLayout()
        add_folder = QPushButton("Add folder…")
        add_folder.clicked.connect(self._on_add_folder)
        toolbar.addWidget(add_folder)
        add_zip = QPushButton("Add zip…")
        add_zip.clicked.connect(self._on_add_zip)
        toolbar.addWidget(add_zip)
        toolbar.addStretch(1)
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self._refresh_library)
        toolbar.addWidget(refresh)
        layout.addLayout(toolbar)

        self.library_empty = QLabel(
            "No games yet — search above or add your own folder."
        )
        self.library_empty.setObjectName("EmptyStateLabel")
        self.library_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.library_empty)

        self.library_list = QListWidget()
        self.library_list.setVisible(False)
        self.library_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.library_list.customContextMenuRequested.connect(self._library_context_menu)
        self.library_list.itemDoubleClicked.connect(lambda _: self._on_play())
        layout.addWidget(self.library_list, 1)

        actions = QHBoxLayout()
        play = QPushButton("Play")
        play.setObjectName("PlayButton")
        play.clicked.connect(self._on_play)
        actions.addWidget(play)
        choose = QPushButton("Choose exe…")
        choose.clicked.connect(self._on_choose_exe)
        actions.addWidget(choose)
        edit = QPushButton("Edit settings…")
        edit.clicked.connect(self._on_edit_settings)
        actions.addWidget(edit)
        open_btn = QPushButton("Open folder")
        open_btn.clicked.connect(self._on_open_folder)
        actions.addWidget(open_btn)
        remove = QPushButton("Remove")
        remove.setObjectName("DangerButton")
        remove.clicked.connect(self._on_remove)
        actions.addWidget(remove)
        actions.addStretch(1)
        layout.addLayout(actions)
        return page

    def _build_settings_page(self) -> QWidget:
        page = QWidget()
        form = QFormLayout(page)
        llm = self.config.get("llm") or {}

        self.llm_base = QLineEdit(str(llm.get("base_url") or ""))
        self.llm_key = QLineEdit(str(llm.get("api_key") or ""))
        self.llm_key.setEchoMode(QLineEdit.EchoMode.Password)

        self.llm_model = QComboBox()
        self.llm_model.setEditable(True)
        self.llm_model.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.llm_model.setMinimumContentsLength(32)
        self.llm_model.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        # Seed with saved model + any previously cached catalog
        saved_model = str(llm.get("model") or "").strip()
        cached = list(llm.get("available_models") or [])
        if cached:
            self._populate_model_combo(cached, prefer=saved_model)
        elif saved_model:
            self.llm_model.addItem(saved_model, saved_model)
            self.llm_model.setCurrentIndex(0)
        else:
            self.llm_model.setEditText("openai/gpt-4o-mini")

        form.addRow("LLM base URL", self.llm_base)
        form.addRow("API key", self.llm_key)
        form.addRow("Model", self.llm_model)

        note = QLabel(
            "LLM is optional. All core flows work without a key. "
            "Save settings with an OpenRouter (or compatible) API key to refresh "
            "the model list from the provider."
        )
        note.setWordWrap(True)
        note.setObjectName("SubtitleLabel")
        form.addRow(note)

        self.models_status = QLabel("")
        self.models_status.setObjectName("SubtitleLabel")
        form.addRow(self.models_status)

        btn_row = QHBoxLayout()
        save = QPushButton("Save settings")
        save.setObjectName("AccentButton")
        save.clicked.connect(self._on_save_settings)
        btn_row.addWidget(save)
        refresh = QPushButton("Refresh models")
        refresh.clicked.connect(self._on_refresh_models)
        btn_row.addWidget(refresh)
        test = QPushButton("Test connection")
        test.clicked.connect(self._on_test_llm)
        btn_row.addWidget(test)
        btn_row.addStretch(1)
        form.addRow(btn_row)

        paths = QLabel(
            f"Library: {self.config.get('library_path')}\n"
            f"DOSBox: {self.config.get('dosbox_path')}"
        )
        paths.setObjectName("SubtitleLabel")
        form.addRow("Paths", paths)
        return page

    # ── DOSBox setup ─────────────────────────────────────────────────

    def _refresh_dosbox_status(self) -> None:
        exe = find_exe(self.config["dosbox_path"])
        if exe:
            self.dosbox_status.setText(f"DOSBox: {exe.name}")
            self.setup_btn.setText("Reinstall DOSBox")
        else:
            self.dosbox_status.setText("DOSBox: not installed")
            self.setup_btn.setText("Set up DOSBox")

    def _on_setup_dosbox(self) -> None:
        if self._busy():
            return

        def work(progress):
            return ensure_installed(self.config["dosbox_path"], progress_cb=progress)

        self._start_worker(work, on_ok=self._dosbox_ready, label="Setting up DOSBox Staging…")

    def _dosbox_ready(self, exe: Path) -> None:
        self._refresh_dosbox_status()
        self.status.showMessage(f"DOSBox Staging ready: {exe}")
        QMessageBox.information(self, "DOSBox Staging", f"Installed successfully:\n{exe}")

    # ── Search / install ─────────────────────────────────────────────

    def _on_search(self) -> None:
        if self._busy():
            return
        query = self.search_edit.text().strip()
        if not query:
            QMessageBox.information(self, "Search", "Enter a game name to search.")
            return

        llm_cfg = self.config.get("llm") or {}

        def work(progress):
            progress("Resolving name…", 5)
            resolved = llm_mod.resolve_name(query, llm_cfg)
            terms = resolved.get("search_terms") or query
            progress(f"Searching for “{terms}”…", 20)
            try:
                results = search_all(terms)
            except RuntimeError:
                results = []
            # LLM-resolved terms can be too specific; fall back to the user's words.
            if not results and terms.lower() != query.lower():
                progress(f"No hits for “{terms}” — trying “{query}”…", 55)
                results = search_all(query)
            return {"results": results, "resolved": resolved}

        self._start_worker(work, on_ok=self._show_results, label="Searching…")

    def _show_results(self, payload: dict) -> None:
        self._results = list(payload.get("results") or [])
        self.results_list.clear()
        if not self._results:
            self.results_list.setVisible(False)
            self.search_empty.setVisible(True)
            self.search_empty.setText(
                "No results. Try different words, or add a local folder/zip."
            )
            self.status.showMessage("No search results")
            return
        self.search_empty.setVisible(False)
        self.results_list.setVisible(True)
        for idx, r in enumerate(self._results):
            badge = "IA" if r.source == "internet_archive" else "CDG"
            year = f" · {r.year}" if r.year else ""
            text = f"[{badge}] {r.title}{year} · {r.size_label()}"
            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, idx)
            self.results_list.addItem(item)

            row = QWidget()
            hl = QHBoxLayout(row)
            hl.setContentsMargins(10, 8, 10, 8)
            hl.setSpacing(12)
            lab = QLabel(text)
            lab.setWordWrap(True)
            hl.addWidget(lab, 1)
            get_btn = QPushButton("Get")
            get_btn.setObjectName("AccentButton")
            get_btn.setMinimumHeight(34)
            get_btn.setMinimumWidth(72)
            get_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            get_btn.clicked.connect(lambda _checked=False, i=idx: self._on_get(i))
            hl.addWidget(get_btn, 0, Qt.AlignmentFlag.AlignVCenter)
            self.results_list.setItemWidget(item, row)
            hint = row.sizeHint()
            item.setSizeHint(QSize(max(hint.width(), 200), max(hint.height(), 56)))

        resolved = payload.get("resolved") or {}
        self.status.showMessage(
            f"{len(self._results)} result(s)"
            + (
                f" · resolved as “{resolved.get('title')}”"
                if resolved.get("title")
                else ""
            )
        )

    def _on_get(self, index: int) -> None:
        if self._busy():
            return
        if index < 0 or index >= len(self._results):
            return
        result = self._results[index]
        llm_cfg = self.config.get("llm") or {}
        lib = self.library

        def work(progress):
            progress(f"Preparing download for {result.title}…", 5)
            tmp_dir = Path(tempfile.mkdtemp(prefix="dos_dl_"))
            try:
                if result.source == "internet_archive":
                    url, size = resolve_ia_download(result.source_id)
                    progress(f"Downloading from Internet Archive ({size} bytes)…", 15)
                else:
                    url, title_hint = resolve_classicdosgames_download(result.detail_url)
                    progress("Downloading from classicdosgames…", 15)
                zip_path = tmp_dir / "game.zip"
                download_file(url, zip_path, progress_cb=progress)
                progress("Installing into library…", 85)
                settings = llm_mod.suggest_settings(result.title, result.year, llm_cfg)
                overrides = {
                    "cycles": settings.get("cycles") or "auto",
                }
                if settings.get("machine"):
                    overrides["machine"] = settings["machine"]
                if settings.get("sound"):
                    overrides["sound"] = settings["sound"]

                meta = lib.install_from_zip(
                    zip_path,
                    title=result.title,
                    source=result.source,
                    source_id=result.source_id,
                    year=result.year,
                    conf_overrides=overrides,
                )

                # Optional LLM exe override
                game_dir = lib.game_dir(meta.slug)
                files = [
                    p.relative_to(game_dir).as_posix()
                    for p in list_executables(game_dir)
                ]
                pick = llm_mod.pick_exe_with_llm(result.title, files, llm_cfg)
                if pick and pick.get("exe"):
                    candidate = str(pick["exe"]).replace("\\", "/")
                    if (game_dir / candidate).is_file():
                        meta = lib.set_exe(meta.slug, candidate)

                if not lib.is_ready(meta):
                    raise RuntimeError(
                        "Install finished but the game is not ready "
                        "(missing exe or dosbox.conf)."
                    )
                return meta
            finally:
                shutil.rmtree(tmp_dir, ignore_errors=True)

        self._start_worker(work, on_ok=self._install_done, label=f"Getting {result.title}…")

    def _install_done(self, meta) -> None:
        self._refresh_library()
        self.tabs.setCurrentIndex(1)
        self.status.showMessage(f"Installed: {meta.title} → {meta.exe}")
        QMessageBox.information(
            self,
            "Installed",
            f"“{meta.title}” is ready.\nExecutable: {meta.exe}\nClick Play to launch.",
        )

    # ── Library actions ──────────────────────────────────────────────

    def _refresh_library(self) -> None:
        self.library_list.clear()
        games = self.library.list_games()
        if not games:
            self.library_list.setVisible(False)
            self.library_empty.setVisible(True)
            return
        self.library_empty.setVisible(False)
        self.library_list.setVisible(True)
        for g in games:
            ready = "●" if self.library.is_ready(g) else "○"
            year = f" ({g.year})" if g.year else ""
            item = QListWidgetItem(f"{ready}  {g.title}{year}  —  {g.exe or 'no exe'}")
            item.setData(Qt.ItemDataRole.UserRole, g.slug)
            self.library_list.addItem(item)

    def _selected_slug(self) -> str | None:
        item = self.library_list.currentItem()
        if not item:
            return None
        return item.data(Qt.ItemDataRole.UserRole)

    def _on_play(self) -> None:
        slug = self._selected_slug()
        if not slug:
            QMessageBox.information(self, "Play", "Select a game from the library.")
            return
        try:
            meta = self.library.load_metadata(self.library.game_dir(slug))
            if not self.library.is_ready(meta):
                raise RuntimeError(
                    "This game is not ready — missing executable or dosbox.conf."
                )
            exe = find_exe(self.config["dosbox_path"])
            if exe is None:
                raise RuntimeError(
                    "DOSBox Staging is not installed. Click “Set up DOSBox” first."
                )
            game_dir = self.library.game_dir(slug)
            conf = game_dir / (meta.conf or "dosbox.conf")
            launch(exe, game_dir, conf)
            self.library.mark_played(slug)
            self._refresh_library()
            self.status.showMessage(f"Launched {meta.title}")
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Play failed", str(exc))

    def _on_choose_exe(self) -> None:
        slug = self._selected_slug()
        if not slug:
            return
        game_dir = self.library.game_dir(slug)
        ranked = rank_executables(game_dir, game_slug=slug)
        if not ranked:
            QMessageBox.warning(self, "Choose exe", "No executables found in this game folder.")
            return
        labels = [f"{c.relative_path}  (score {c.score:.0f})" for c in ranked]
        choice, ok = QInputDialog.getItem(
            self, "Choose executable", "Executable:", labels, 0, False
        )
        if not ok or not choice:
            return
        rel = choice.split("  (score")[0].strip()
        try:
            self.library.set_exe(slug, rel)
            self._refresh_library()
            self.status.showMessage(f"Exe set to {rel}")
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Choose exe", str(exc))

    def _on_edit_settings(self) -> None:
        slug = self._selected_slug()
        if not slug:
            return
        meta = self.library.load_metadata(self.library.game_dir(slug))
        overrides = dict(meta.conf_overrides or {})
        cycles, ok = QInputDialog.getText(
            self, "Edit settings", "cycles:", text=str(overrides.get("cycles", "auto"))
        )
        if not ok:
            return
        machine, ok2 = QInputDialog.getText(
            self, "Edit settings", "machine (optional):", text=str(overrides.get("machine", ""))
        )
        if not ok2:
            return
        try:
            patch = {"cycles": cycles.strip() or "auto"}
            if machine.strip():
                patch["machine"] = machine.strip()
            self.library.apply_conf_overrides(slug, patch)
            self.status.showMessage("Settings updated")
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Edit settings", str(exc))

    def _on_open_folder(self) -> None:
        slug = self._selected_slug()
        if not slug:
            return
        path = self.library.game_dir(slug)
        try:
            import os

            os.startfile(str(path))  # type: ignore[attr-defined]
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Open folder", str(exc))

    def _on_remove(self) -> None:
        slug = self._selected_slug()
        if not slug:
            return
        meta = self.library.load_metadata(self.library.game_dir(slug))
        ans = QMessageBox.question(
            self,
            "Remove game",
            f"Remove “{meta.title}” from the library?\nFiles under games/{slug}/ will be deleted.",
        )
        if ans != QMessageBox.StandardButton.Yes:
            return
        self.library.remove_game(slug)
        self._refresh_library()
        self.status.showMessage(f"Removed {meta.title}")

    def _on_add_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select game folder")
        if not folder:
            return
        title, ok = QInputDialog.getText(
            self, "Game title", "Title:", text=Path(folder).name
        )
        if not ok or not title.strip():
            return
        try:
            meta = self.library.install_from_folder(folder, title=title.strip())
            self._refresh_library()
            self.tabs.setCurrentIndex(1)
            self.status.showMessage(f"Added {meta.title} ({meta.exe})")
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Add folder", str(exc))

    def _on_add_zip(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Select game zip", "", "Zip archives (*.zip)"
        )
        if not path:
            return
        title, ok = QInputDialog.getText(
            self, "Game title", "Title:", text=Path(path).stem
        )
        if not ok or not title.strip():
            return
        try:
            meta = self.library.install_from_zip(path, title=title.strip())
            self._refresh_library()
            self.tabs.setCurrentIndex(1)
            self.status.showMessage(f"Added {meta.title} ({meta.exe})")
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Add zip", str(exc))

    def _library_context_menu(self, pos: QPoint) -> None:
        # Simple: select item under cursor; actions are already on the toolbar
        item = self.library_list.itemAt(pos)
        if item:
            self.library_list.setCurrentItem(item)

    # ── Settings ─────────────────────────────────────────────────────

    def _selected_model(self) -> str:
        return self.llm_model.currentText().strip()

    def _populate_model_combo(
        self,
        models: list[dict[str, str]] | list[str],
        *,
        prefer: str = "",
    ) -> None:
        prefer = (prefer or self._selected_model()).strip()
        self.llm_model.blockSignals(True)
        self.llm_model.clear()
        ids: list[str] = []
        for entry in models:
            if isinstance(entry, dict):
                model_id = str(entry.get("id") or "").strip()
                name = str(entry.get("name") or model_id).strip()
            else:
                model_id = str(entry).strip()
                name = model_id
            if not model_id:
                continue
            label = model_id if name == model_id else f"{model_id}  —  {name}"
            self.llm_model.addItem(label, model_id)
            ids.append(model_id)
        if prefer:
            # Prefer matching by stored id (userData), else by edit text
            idx = self.llm_model.findData(prefer)
            if idx < 0:
                idx = self.llm_model.findText(prefer, Qt.MatchFlag.MatchStartsWith)
            if idx >= 0:
                self.llm_model.setCurrentIndex(idx)
            else:
                self.llm_model.setEditText(prefer)
        elif self.llm_model.count() > 0:
            self.llm_model.setCurrentIndex(0)
        self.llm_model.blockSignals(False)
        if hasattr(self, "models_status"):
            self.models_status.setText(f"{len(ids)} chat-capable model(s) available")

    def _persist_settings_from_form(self) -> None:
        self.config.setdefault("llm", {})
        self.config["llm"]["base_url"] = self.llm_base.text().strip()
        self.config["llm"]["api_key"] = self.llm_key.text()
        idx = self.llm_model.currentIndex()
        data = self.llm_model.itemData(idx) if idx >= 0 else None
        edit = self._selected_model()
        if data is not None and idx >= 0 and edit in {
            str(data),
            self.llm_model.itemText(idx),
        }:
            model = str(data).strip()
        else:
            # Custom typed id, or label stripped to id before " — "
            model = edit.split("  —  ", 1)[0].strip() if edit else ""
        self.config["llm"]["model"] = model
        self.config["llm"]["enabled"] = bool(self.llm_key.text().strip())
        save_config(self.config)

    def _on_save_settings(self) -> None:
        self._persist_settings_from_form()
        self.status.showMessage("Settings saved")
        key = self.llm_key.text().strip()
        if key:
            self._start_model_refresh(show_dialog_on_empty_key=False)
        else:
            if hasattr(self, "models_status"):
                self.models_status.setText("No API key — model list not refreshed.")
            QMessageBox.information(
                self,
                "Settings",
                "Settings saved to config.json.\n"
                "Add an API key and Save again to load models from the provider.",
            )

    def _on_refresh_models(self) -> None:
        self._persist_settings_from_form()
        self._start_model_refresh(show_dialog_on_empty_key=True)

    def _start_model_refresh(self, *, show_dialog_on_empty_key: bool) -> None:
        if self._busy():
            return
        base_url = self.llm_base.text().strip()
        api_key = self.llm_key.text().strip()
        if not api_key:
            if show_dialog_on_empty_key:
                QMessageBox.information(
                    self, "Refresh models", "Enter an API key first, then Save / Refresh."
                )
            return

        def work(progress):
            progress("Fetching models from provider…", 20)
            models = llm_mod.list_models(base_url=base_url, api_key=api_key)
            progress(f"Loaded {len(models)} models", 100)
            return models

        self._start_worker(
            work,
            on_ok=self._on_models_loaded,
            label="Refreshing model list…",
        )

    def _on_models_loaded(self, models: object) -> None:
        model_list = list(models or [])
        prefer = str((self.config.get("llm") or {}).get("model") or "")
        self._populate_model_combo(model_list, prefer=prefer)
        # Cache ids in config for next launch
        self.config.setdefault("llm", {})
        self.config["llm"]["available_models"] = [
            {"id": m["id"], "name": m.get("name", m["id"])}
            if isinstance(m, dict)
            else {"id": str(m), "name": str(m)}
            for m in model_list
        ]
        # Keep the currently selected model after refresh
        self._persist_settings_from_form()
        count = len(model_list)
        self.status.showMessage(f"Loaded {count} model(s)")
        QMessageBox.information(
            self,
            "Models",
            f"Loaded {count} chat-capable model(s) from the provider.\n"
            "Pick one from the Model dropdown.",
        )

    def _on_test_llm(self) -> None:
        self._persist_settings_from_form()
        cfg = {
            "base_url": self.llm_base.text().strip(),
            "api_key": self.llm_key.text(),
            "model": self.config.get("llm", {}).get("model") or self._selected_model(),
            "timeout_seconds": 20,
        }
        ok, msg = llm_mod.test_connection(cfg)
        if ok:
            QMessageBox.information(self, "LLM test", msg)
        else:
            QMessageBox.warning(self, "LLM test", msg)

    # ── Workers / window ─────────────────────────────────────────────

    def _busy(self) -> bool:
        if self._worker is not None and self._worker.isRunning():
            QMessageBox.information(self, "Busy", "Please wait for the current task to finish.")
            return True
        return False

    def _start_worker(self, fn, *, on_ok, label: str) -> None:
        self.progress.setVisible(True)
        self.progress.setValue(0)
        self.status.showMessage(label)
        self.search_btn.setEnabled(False)
        self.setup_btn.setEnabled(False)

        worker = Worker(fn, self)
        self._worker = worker

        def on_progress(message: str, percent: int) -> None:
            self.progress.setValue(max(0, min(100, percent)))
            self.status.showMessage(message)

        def on_fail(message: str) -> None:
            self._cleanup_worker()
            self.status.showMessage(f"Failed: {message[:160]}")
            QMessageBox.warning(self, "Error", message)

        def on_finish(result: object) -> None:
            self._cleanup_worker()
            try:
                on_ok(result)
            except Exception as exc:  # noqa: BLE001
                QMessageBox.warning(self, "Error", str(exc))

        worker.progress.connect(on_progress)
        worker.failed.connect(on_fail)
        worker.finished_ok.connect(on_finish)
        worker.start()

    def _cleanup_worker(self) -> None:
        self.progress.setVisible(False)
        self.search_btn.setEnabled(True)
        self.setup_btn.setEnabled(True)
        self._worker = None

    def closeEvent(self, event: QCloseEvent) -> None:
        geo = self.geometry()
        self.config["window"] = {
            "x": geo.x(),
            "y": geo.y(),
            "width": geo.width(),
            "height": geo.height(),
        }
        save_config(self.config)
        super().closeEvent(event)

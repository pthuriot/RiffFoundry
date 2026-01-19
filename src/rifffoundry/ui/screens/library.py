"""Library screen - browse and manage generated takes."""

from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QFrame,
    QComboBox, QLineEdit, QGroupBox, QFileDialog, QMessageBox
)
from PySide6.QtCore import Qt, Signal

from rifffoundry.utils.paths import get_takes_dir, get_exports_dir
from rifffoundry.utils.debug_logger import info


class LibraryScreen(QWidget):
    """Library browser for saved takes and exports.

    Features:
    - Browse exported MIDI files
    - Search and filter
    - Tag and rate takes
    - Organize into collections
    """

    take_selected = Signal(str)  # take_id

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()

    def _setup_ui(self):
        """Setup the library screen UI."""
        layout = QVBoxLayout(self)

        # Header
        header = QHBoxLayout()

        title = QLabel("Library")
        title.setObjectName("titleLabel")
        header.addWidget(title)

        header.addStretch()

        self.btn_refresh = QPushButton("Refresh")
        self.btn_refresh.clicked.connect(self._refresh_library)
        header.addWidget(self.btn_refresh)

        self.btn_open_folder = QPushButton("Open Folder")
        self.btn_open_folder.clicked.connect(self._open_exports_folder)
        header.addWidget(self.btn_open_folder)

        layout.addLayout(header)

        # Filters
        filter_group = QGroupBox("Filters")
        filter_layout = QHBoxLayout(filter_group)

        filter_layout.addWidget(QLabel("Search:"))
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Search takes...")
        self.search_edit.textChanged.connect(self._filter_table)
        filter_layout.addWidget(self.search_edit)

        filter_layout.addWidget(QLabel("Rating:"))
        self.rating_combo = QComboBox()
        self.rating_combo.addItems(["All", "⭐⭐⭐⭐⭐", "⭐⭐⭐⭐", "⭐⭐⭐", "⭐⭐", "⭐", "Unrated"])
        self.rating_combo.currentIndexChanged.connect(self._filter_table)
        filter_layout.addWidget(self.rating_combo)

        filter_layout.addWidget(QLabel("Tag:"))
        self.tag_combo = QComboBox()
        self.tag_combo.addItems(["All", "Favorites", "Verse", "Chorus", "Breakdown", "Riff"])
        self.tag_combo.currentIndexChanged.connect(self._filter_table)
        filter_layout.addWidget(self.tag_combo)

        layout.addWidget(filter_group)

        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels([
            "Name", "Seed", "BPM", "Bars", "Role", "Rating"
        ])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.doubleClicked.connect(self._on_double_click)
        layout.addWidget(self.table)

        # Actions
        actions = QHBoxLayout()

        self.btn_play = QPushButton("▶ Play")
        self.btn_play.setEnabled(False)
        actions.addWidget(self.btn_play)

        self.btn_export = QPushButton("Export Copy")
        self.btn_export.setEnabled(False)
        actions.addWidget(self.btn_export)

        self.btn_delete = QPushButton("Delete")
        self.btn_delete.setEnabled(False)
        actions.addWidget(self.btn_delete)

        actions.addStretch()

        self.btn_import = QPushButton("Import MIDI...")
        self.btn_import.clicked.connect(self._import_midi)
        actions.addWidget(self.btn_import)

        layout.addLayout(actions)

        # Initial load
        self._refresh_library()

    def _refresh_library(self):
        """Refresh the library list from disk."""
        self.table.setRowCount(0)

        exports_dir = get_exports_dir()
        if not exports_dir.exists():
            return

        # Find MIDI files
        midi_files = list(exports_dir.glob("*.mid"))
        midi_files.extend(exports_dir.glob("**/*.mid"))

        for midi_file in midi_files:
            self._add_file_row(midi_file)

        info(f"Library refreshed: {len(midi_files)} files")

    def _add_file_row(self, path: Path):
        """Add a file to the table."""
        row = self.table.rowCount()
        self.table.insertRow(row)

        # Parse filename for info (format: riff_SEED.mid)
        name = path.stem
        seed = "?"
        if "_" in name:
            parts = name.split("_")
            if len(parts) >= 2 and parts[1].isdigit():
                seed = parts[1]

        self.table.setItem(row, 0, QTableWidgetItem(name))
        self.table.setItem(row, 1, QTableWidgetItem(seed))
        self.table.setItem(row, 2, QTableWidgetItem("140"))  # Default, would need metadata
        self.table.setItem(row, 3, QTableWidgetItem("4"))
        self.table.setItem(row, 4, QTableWidgetItem("RIFF"))
        self.table.setItem(row, 5, QTableWidgetItem(""))

        # Store path in first column
        self.table.item(row, 0).setData(Qt.ItemDataRole.UserRole, str(path))

    def _filter_table(self):
        """Filter table based on search and filters."""
        search = self.search_edit.text().lower()

        for row in range(self.table.rowCount()):
            name_item = self.table.item(row, 0)
            if name_item:
                name = name_item.text().lower()
                show = search in name if search else True
                self.table.setRowHidden(row, not show)

    def _on_double_click(self, index):
        """Handle double-click on table row."""
        row = index.row()
        name_item = self.table.item(row, 0)
        if name_item:
            path = name_item.data(Qt.ItemDataRole.UserRole)
            if path:
                self._open_file(path)

    def _open_file(self, path: str):
        """Open a MIDI file in default application."""
        import subprocess
        import sys

        if sys.platform == "win32":
            subprocess.run(["start", "", path], shell=True)
        elif sys.platform == "darwin":
            subprocess.run(["open", path])
        else:
            subprocess.run(["xdg-open", path])

    def _open_exports_folder(self):
        """Open exports folder in file manager."""
        import subprocess
        import sys

        exports_dir = get_exports_dir()
        if sys.platform == "win32":
            subprocess.run(["explorer", str(exports_dir)])
        elif sys.platform == "darwin":
            subprocess.run(["open", str(exports_dir)])
        else:
            subprocess.run(["xdg-open", str(exports_dir)])

    def _import_midi(self):
        """Import external MIDI file."""
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Import MIDI File",
            "",
            "MIDI Files (*.mid *.midi)"
        )

        if path:
            # TODO: Implement MIDI import
            QMessageBox.information(
                self, "Import",
                "MIDI import not yet implemented.\n"
                "Place files in the Exports folder and click Refresh."
            )

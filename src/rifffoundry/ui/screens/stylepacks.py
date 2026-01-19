"""StylePacks screen - manage and import style packs."""

from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QGroupBox, QFormLayout,
    QLineEdit, QTextEdit, QSplitter, QFrame, QMessageBox,
    QFileDialog, QProgressBar
)
from PySide6.QtCore import Qt, Signal

from rifffoundry.style.stylepack import (
    StylePack, list_style_packs, build_stylepack_from_all_libraries
)
from rifffoundry.style.riffforge_import import import_riffforge_export
from rifffoundry.patterns.library import get_guitar_library_manager, get_bass_library_manager
from rifffoundry.drums.library import get_drum_library_manager
from rifffoundry.utils.paths import get_stylepacks_dir
from rifffoundry.utils.debug_logger import info, debug


class StylePacksScreen(QWidget):
    """StylePacks management screen.

    Features:
    - View installed style packs
    - Import from RiffForge exports
    - View style pack details
    - Delete style packs
    """

    stylepack_selected = Signal(str)  # pack name

    def __init__(self, parent=None):
        super().__init__(parent)
        self._packs = {}
        self._setup_ui()
        self._load_packs()

    def _setup_ui(self):
        """Setup the stylepacks screen UI."""
        layout = QVBoxLayout(self)

        # Header
        header = QHBoxLayout()

        title = QLabel("StylePacks")
        title.setObjectName("titleLabel")
        header.addWidget(title)

        header.addStretch()

        self.btn_build = QPushButton("Build from Library")
        self.btn_build.setToolTip("Build a StylePack from all imported patterns (guitar, bass, drums)")
        self.btn_build.clicked.connect(self._build_from_library)
        header.addWidget(self.btn_build)

        self.btn_import = QPushButton("Import from RiffForge")
        self.btn_import.clicked.connect(self._import_riffforge)
        header.addWidget(self.btn_import)

        self.btn_refresh = QPushButton("Refresh")
        self.btn_refresh.clicked.connect(self._load_packs)
        header.addWidget(self.btn_refresh)

        layout.addLayout(header)

        # Info box
        info_box = QFrame()
        info_box.setObjectName("infoBox")
        info_layout = QVBoxLayout(info_box)
        info_layout.setContentsMargins(12, 8, 12, 8)

        info_label = QLabel(
            "StylePacks contain learned style features from your reference library. "
            "Export from RiffForge to create a StylePack, then import here."
        )
        info_label.setWordWrap(True)
        info_label.setObjectName("infoLabel")
        info_layout.addWidget(info_label)

        layout.addWidget(info_box)

        # Main content
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left: Pack list
        left_panel = QFrame()
        left_layout = QVBoxLayout(left_panel)

        left_layout.addWidget(QLabel("Installed StylePacks"))

        self.pack_list = QListWidget()
        self.pack_list.currentItemChanged.connect(self._on_pack_selected)
        left_layout.addWidget(self.pack_list)

        splitter.addWidget(left_panel)

        # Right: Pack details
        right_panel = QFrame()
        right_layout = QVBoxLayout(right_panel)

        # Info group
        info_group = QGroupBox("StylePack Info")
        info_grp_layout = QFormLayout(info_group)

        self.name_label = QLabel()
        info_grp_layout.addRow("Name:", self.name_label)

        self.desc_edit = QTextEdit()
        self.desc_edit.setReadOnly(True)
        self.desc_edit.setMaximumHeight(60)
        info_grp_layout.addRow("Description:", self.desc_edit)

        self.ref_count_label = QLabel()
        info_grp_layout.addRow("Reference Count:", self.ref_count_label)

        self.bars_label = QLabel()
        info_grp_layout.addRow("Bars Analyzed:", self.bars_label)

        right_layout.addWidget(info_group)

        # Rhythm features
        rhythm_group = QGroupBox("Rhythm Features")
        rhythm_layout = QFormLayout(rhythm_group)

        self.notes_per_bar_label = QLabel()
        rhythm_layout.addRow("Notes per Bar:", self.notes_per_bar_label)

        self.rest_ratio_label = QLabel()
        rhythm_layout.addRow("Rest Ratio:", self.rest_ratio_label)

        self.run_length_label = QLabel()
        rhythm_layout.addRow("Avg Run Length:", self.run_length_label)

        self.accent_density_label = QLabel()
        rhythm_layout.addRow("Accent Density:", self.accent_density_label)

        right_layout.addWidget(rhythm_group)

        # Articulation features
        artic_group = QGroupBox("Articulation Features")
        artic_layout = QFormLayout(artic_group)

        self.palm_mute_label = QLabel()
        artic_layout.addRow("Palm Mute Ratio:", self.palm_mute_label)

        self.staccato_label = QLabel()
        artic_layout.addRow("Staccato Ratio:", self.staccato_label)

        self.accent_ratio_label = QLabel()
        artic_layout.addRow("Accent Ratio:", self.accent_ratio_label)

        right_layout.addWidget(artic_group)

        # Pitch features
        pitch_group = QGroupBox("Pitch Features")
        pitch_layout = QFormLayout(pitch_group)

        self.interval_label = QLabel()
        self.interval_label.setWordWrap(True)
        self.interval_label.setObjectName("monoLabel")
        pitch_layout.addRow("Top Intervals:", self.interval_label)

        self.pitch_class_label = QLabel()
        self.pitch_class_label.setWordWrap(True)
        self.pitch_class_label.setObjectName("monoLabel")
        pitch_layout.addRow("Pitch Classes:", self.pitch_class_label)

        self.avg_velocity_label = QLabel()
        pitch_layout.addRow("Avg Velocity:", self.avg_velocity_label)

        right_layout.addWidget(pitch_group)

        # Token distribution
        token_group = QGroupBox("Token Distribution")
        token_layout = QVBoxLayout(token_group)

        self.token_label = QLabel()
        self.token_label.setWordWrap(True)
        self.token_label.setObjectName("monoLabel")
        token_layout.addWidget(self.token_label)

        right_layout.addWidget(token_group)

        right_layout.addStretch()

        # Action buttons
        actions = QHBoxLayout()

        self.btn_use = QPushButton("Use in Generator")
        self.btn_use.clicked.connect(self._use_pack)
        self.btn_use.setEnabled(False)
        actions.addWidget(self.btn_use)

        self.btn_delete = QPushButton("Delete")
        self.btn_delete.clicked.connect(self._delete_pack)
        self.btn_delete.setEnabled(False)
        actions.addWidget(self.btn_delete)

        right_layout.addLayout(actions)

        splitter.addWidget(right_panel)
        splitter.setSizes([250, 550])

        layout.addWidget(splitter)

    def _load_packs(self):
        """Load style packs into list."""
        self.pack_list.clear()
        self._packs.clear()

        # Clear display
        self._clear_display()

        # Load from disk
        pack_paths = list_style_packs()

        for path in pack_paths:
            try:
                pack = StylePack.load(path)
                self._packs[pack.name] = pack

                item = QListWidgetItem()
                item.setText(f"🎨 {pack.name}")
                item.setData(Qt.ItemDataRole.UserRole, pack.name)
                item.setToolTip(pack.description or path.name)
                self.pack_list.addItem(item)
            except Exception as e:
                info(f"Failed to load style pack {path}: {e}")

        info(f"Loaded {len(self._packs)} style packs")

        # Update button states
        has_packs = len(self._packs) > 0
        self.btn_use.setEnabled(False)
        self.btn_delete.setEnabled(False)

    def _clear_display(self):
        """Clear the details display."""
        self.name_label.setText("-")
        self.desc_edit.clear()
        self.ref_count_label.setText("-")
        self.bars_label.setText("-")
        self.notes_per_bar_label.setText("-")
        self.rest_ratio_label.setText("-")
        self.run_length_label.setText("-")
        self.accent_density_label.setText("-")
        self.palm_mute_label.setText("-")
        self.staccato_label.setText("-")
        self.accent_ratio_label.setText("-")
        self.interval_label.setText("-")
        self.pitch_class_label.setText("-")
        self.avg_velocity_label.setText("-")
        self.token_label.setText("-")

    def _on_pack_selected(self, current, previous):
        """Handle style pack selection."""
        if not current:
            self.btn_use.setEnabled(False)
            self.btn_delete.setEnabled(False)
            return

        pack_name = current.data(Qt.ItemDataRole.UserRole)
        pack = self._packs.get(pack_name)

        if pack:
            self._display_pack(pack)
            self.btn_use.setEnabled(True)
            self.btn_delete.setEnabled(True)

    def _display_pack(self, pack: StylePack):
        """Display style pack details."""
        self.name_label.setText(pack.name)
        self.desc_edit.setText(pack.description or "(No description)")
        self.ref_count_label.setText(str(pack.reference_count))
        self.bars_label.setText(str(pack.total_bars_analyzed))

        # Rhythm
        self.notes_per_bar_label.setText(f"{pack.rhythm.notes_per_bar:.1f}")
        self.rest_ratio_label.setText(f"{pack.rhythm.rest_ratio:.1%}")
        self.run_length_label.setText(f"{pack.rhythm.avg_run_length:.1f}")
        self.accent_density_label.setText(f"{pack.rhythm.accent_density:.1%}")

        # Articulation
        self.palm_mute_label.setText(f"{pack.articulation.palm_mute_ratio:.1%}")
        self.staccato_label.setText(f"{pack.articulation.staccato_ratio:.1%}")
        self.accent_ratio_label.setText(f"{pack.articulation.accent_ratio:.1%}")

        # Pitch features
        if pack.pitch.interval_histogram:
            # Show top 5 intervals
            sorted_intervals = sorted(
                pack.pitch.interval_histogram.items(),
                key=lambda x: -x[1]
            )[:5]
            interval_str = ", ".join(
                f"{iv:+d}: {pct:.0%}" for iv, pct in sorted_intervals
            )
            self.interval_label.setText(interval_str)
        else:
            self.interval_label.setText("(Not available)")

        if pack.pitch.pitch_class_histogram:
            # Show pitch class distribution
            note_names = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
            sorted_pcs = sorted(
                pack.pitch.pitch_class_histogram.items(),
                key=lambda x: -x[1]
            )[:5]
            pc_str = ", ".join(
                f"{note_names[pc % 12]}: {pct:.0%}" for pc, pct in sorted_pcs
            )
            self.pitch_class_label.setText(pc_str)
        else:
            self.pitch_class_label.setText("(Not available)")

        self.avg_velocity_label.setText(f"{pack.articulation.avg_velocity:.0f}")

        # Token distribution
        if pack.token_distribution:
            token_str = ", ".join(
                f"{t}: {v:.0%}" for t, v in sorted(pack.token_distribution.items())
            )
            self.token_label.setText(token_str)
        else:
            self.token_label.setText("(Not available)")

    def _import_riffforge(self):
        """Import a RiffForge export file."""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Import RiffForge Export",
            "",
            "JSON Files (*.json);;All Files (*)"
        )

        if not file_path:
            return

        try:
            pack = import_riffforge_export(file_path)

            # Check if pack already exists
            pack_path = get_stylepacks_dir() / f"{pack.name}.json"
            if pack_path.exists():
                reply = QMessageBox.question(
                    self,
                    "Replace StylePack?",
                    f"A StylePack named '{pack.name}' already exists.\nReplace it?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                )
                if reply != QMessageBox.StandardButton.Yes:
                    return

            # Save the pack
            pack.save()

            # Reload list
            self._load_packs()

            # Select the new pack
            for i in range(self.pack_list.count()):
                item = self.pack_list.item(i)
                if item.data(Qt.ItemDataRole.UserRole) == pack.name:
                    self.pack_list.setCurrentItem(item)
                    break

            QMessageBox.information(
                self,
                "Import Successful",
                f"Imported StylePack: {pack.name}\n"
                f"References: {pack.reference_count}\n"
                f"Bars analyzed: {pack.total_bars_analyzed}"
            )

        except Exception as e:
            QMessageBox.critical(
                self,
                "Import Failed",
                f"Failed to import StylePack:\n{e}"
            )

    def _use_pack(self):
        """Select the current pack for use in generator."""
        current = self.pack_list.currentItem()
        if current:
            pack_name = current.data(Qt.ItemDataRole.UserRole)
            self.stylepack_selected.emit(pack_name)
            info(f"Selected style pack: {pack_name}")
            QMessageBox.information(
                self,
                "StylePack Selected",
                f"'{pack_name}' is now selected for generation.\n"
                "Go to Generator to use it."
            )

    def _delete_pack(self):
        """Delete the selected style pack."""
        current = self.pack_list.currentItem()
        if not current:
            return

        pack_name = current.data(Qt.ItemDataRole.UserRole)

        reply = QMessageBox.question(
            self,
            "Delete StylePack?",
            f"Delete '{pack_name}'?\nThis cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply != QMessageBox.StandardButton.Yes:
            return

        try:
            pack_path = get_stylepacks_dir() / f"{pack_name}.json"
            if pack_path.exists():
                pack_path.unlink()

            self._load_packs()

            QMessageBox.information(
                self,
                "Deleted",
                f"StylePack '{pack_name}' has been deleted."
            )

        except Exception as e:
            QMessageBox.critical(
                self,
                "Delete Failed",
                f"Failed to delete StylePack:\n{e}"
            )

    def _build_from_library(self):
        """Build a StylePack from all internal libraries."""
        try:
            # Load all libraries
            guitar_lib = None
            bass_lib = None
            drum_lib = None
            guitar_count = 0
            bass_count = 0
            drum_count = 0

            try:
                guitar_manager = get_guitar_library_manager()
                guitar_lib = guitar_manager.library
                guitar_count = len(guitar_lib.patterns) if guitar_lib else 0
            except Exception as e:
                debug(f"Could not load guitar library: {e}")

            try:
                bass_manager = get_bass_library_manager()
                bass_lib = bass_manager.library
                bass_count = len(bass_lib.patterns) if bass_lib else 0
            except Exception as e:
                debug(f"Could not load bass library: {e}")

            try:
                drum_manager = get_drum_library_manager()
                drum_lib = drum_manager.library
                drum_count = len(drum_lib.patterns) if drum_lib else 0
            except Exception as e:
                debug(f"Could not load drum library: {e}")

            total = guitar_count + bass_count + drum_count

            if total == 0:
                QMessageBox.warning(
                    self,
                    "No Patterns",
                    "No patterns found in any library.\n"
                    "Import patterns first using the Guitar, Bass, or Drum Patterns screens."
                )
                return

            # Build the style pack
            pack = build_stylepack_from_all_libraries(
                guitar_library=guitar_lib,
                bass_library=bass_lib,
                drum_library=drum_lib,
                name="Internal Library"
            )

            # Check if pack already exists
            pack_path = get_stylepacks_dir() / f"{pack.name}.json"
            if pack_path.exists():
                reply = QMessageBox.question(
                    self,
                    "Replace StylePack?",
                    f"A StylePack named '{pack.name}' already exists.\nReplace it?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                )
                if reply != QMessageBox.StandardButton.Yes:
                    return

            # Save the pack
            pack.save()

            # Reload list
            self._load_packs()

            # Select the new pack
            for i in range(self.pack_list.count()):
                item = self.pack_list.item(i)
                if item.data(Qt.ItemDataRole.UserRole) == pack.name:
                    self.pack_list.setCurrentItem(item)
                    break

            QMessageBox.information(
                self,
                "Build Successful",
                f"Built StylePack: {pack.name}\n\n"
                f"Guitar patterns: {guitar_count}\n"
                f"Bass patterns: {bass_count}\n"
                f"Drum patterns: {drum_count}\n"
                f"Total: {total} patterns"
            )

        except Exception as e:
            QMessageBox.critical(
                self,
                "Build Failed",
                f"Failed to build StylePack:\n{e}"
            )

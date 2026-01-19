"""Presets screen - manage generation presets."""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QGroupBox, QFormLayout,
    QLineEdit, QSpinBox, QComboBox, QTextEdit, QSplitter,
    QFrame, QMessageBox
)
from PySide6.QtCore import Qt, Signal

from rifffoundry.core.models import Preset
from rifffoundry.utils.debug_logger import info


class PresetsScreen(QWidget):
    """Presets management screen.

    Features:
    - View built-in presets
    - Create custom presets
    - Edit preset parameters
    - Import/export presets
    """

    preset_selected = Signal(str)  # preset_id

    def __init__(self, parent=None):
        super().__init__(parent)
        self._presets = {}
        self._setup_ui()
        self._load_presets()

    def _setup_ui(self):
        """Setup the presets screen UI."""
        layout = QVBoxLayout(self)

        # Header
        header = QHBoxLayout()

        title = QLabel("Presets")
        title.setObjectName("titleLabel")
        header.addWidget(title)

        header.addStretch()

        self.btn_new = QPushButton("New Preset")
        self.btn_new.clicked.connect(self._new_preset)
        header.addWidget(self.btn_new)

        self.btn_import = QPushButton("Import")
        self.btn_import.clicked.connect(self._import_preset)
        header.addWidget(self.btn_import)

        self.btn_export = QPushButton("Export")
        self.btn_export.clicked.connect(self._export_preset)
        header.addWidget(self.btn_export)

        layout.addLayout(header)

        # Main content
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left: Preset list
        left_panel = QFrame()
        left_layout = QVBoxLayout(left_panel)

        left_layout.addWidget(QLabel("Available Presets"))

        self.preset_list = QListWidget()
        self.preset_list.currentItemChanged.connect(self._on_preset_selected)
        left_layout.addWidget(self.preset_list)

        splitter.addWidget(left_panel)

        # Right: Preset details
        right_panel = QFrame()
        right_layout = QVBoxLayout(right_panel)

        # Info group
        info_group = QGroupBox("Preset Info")
        info_layout = QFormLayout(info_group)

        self.name_edit = QLineEdit()
        self.name_edit.setReadOnly(True)
        info_layout.addRow("Name:", self.name_edit)

        self.desc_edit = QTextEdit()
        self.desc_edit.setReadOnly(True)
        self.desc_edit.setMaximumHeight(60)
        info_layout.addRow("Description:", self.desc_edit)

        self.category_label = QLabel()
        info_layout.addRow("Category:", self.category_label)

        right_layout.addWidget(info_group)

        # Rhythm group
        rhythm_group = QGroupBox("Rhythm Settings")
        rhythm_layout = QFormLayout(rhythm_group)

        self.grouping_label = QLabel()
        rhythm_layout.addRow("Grouping:", self.grouping_label)

        self.accent_label = QLabel()
        rhythm_layout.addRow("Accent Policy:", self.accent_label)

        self.rest_label = QLabel()
        rhythm_layout.addRow("Rest Probability:", self.rest_label)

        self.mute_label = QLabel()
        rhythm_layout.addRow("Palm Mute Prob:", self.mute_label)

        right_layout.addWidget(rhythm_group)

        # Notes group
        notes_group = QGroupBox("Note Pool Settings")
        notes_layout = QFormLayout(notes_group)

        self.intervals_label = QLabel()
        notes_layout.addRow("Intervals:", self.intervals_label)

        self.pool_mode_label = QLabel()
        notes_layout.addRow("Pool Mode:", self.pool_mode_label)

        self.note_count_label = QLabel()
        notes_layout.addRow("Note Count:", self.note_count_label)

        right_layout.addWidget(notes_group)

        # Constraints group
        constraints_group = QGroupBox("Constraints")
        constraints_layout = QFormLayout(constraints_group)

        self.max_chugs_label = QLabel()
        constraints_layout.addRow("Max Chugs:", self.max_chugs_label)

        self.no_repeat_label = QLabel()
        constraints_layout.addRow("No Repeat:", self.no_repeat_label)

        right_layout.addWidget(constraints_group)

        right_layout.addStretch()

        # Action buttons
        actions = QHBoxLayout()

        self.btn_use = QPushButton("Use in Generator")
        self.btn_use.clicked.connect(self._use_preset)
        actions.addWidget(self.btn_use)

        self.btn_duplicate = QPushButton("Duplicate")
        self.btn_duplicate.clicked.connect(self._duplicate_preset)
        actions.addWidget(self.btn_duplicate)

        right_layout.addLayout(actions)

        splitter.addWidget(right_panel)
        splitter.setSizes([250, 550])

        layout.addWidget(splitter)

    def _load_presets(self):
        """Load presets into list."""
        self.preset_list.clear()
        self._presets.clear()

        # Load built-in presets
        for preset in Preset.builtin_presets():
            self._presets[preset.preset_id] = preset

            item = QListWidgetItem()
            item.setText(f"📦 {preset.name}")
            item.setData(Qt.ItemDataRole.UserRole, preset.preset_id)
            self.preset_list.addItem(item)

        # TODO: Load user presets from disk

        info(f"Loaded {len(self._presets)} presets")

    def _on_preset_selected(self, current, previous):
        """Handle preset selection."""
        if not current:
            return

        preset_id = current.data(Qt.ItemDataRole.UserRole)
        preset = self._presets.get(preset_id)

        if preset:
            self._display_preset(preset)

    def _display_preset(self, preset: Preset):
        """Display preset details."""
        self.name_edit.setText(preset.name)
        self.desc_edit.setText(preset.description)
        self.category_label.setText(preset.category)

        self.grouping_label.setText(str(preset.grouping_pattern))
        self.accent_label.setText(preset.accent_policy)
        self.rest_label.setText(f"{preset.rest_probability:.0%}")
        self.mute_label.setText(f"{preset.palm_mute_probability:.0%}")

        self.intervals_label.setText(str(preset.interval_set))
        self.pool_mode_label.setText(preset.note_pool_mode)
        self.note_count_label.setText(str(preset.note_count))

        self.max_chugs_label.setText(str(preset.max_chugs))
        self.no_repeat_label.setText("Yes" if preset.no_repeat_notes else "No")

    def _new_preset(self):
        """Create new preset."""
        QMessageBox.information(
            self, "New Preset",
            "Custom preset creation not yet implemented.\n"
            "Use 'Duplicate' to create a copy of an existing preset."
        )

    def _import_preset(self):
        """Import preset from file."""
        QMessageBox.information(
            self, "Import Preset",
            "Preset import not yet implemented."
        )

    def _export_preset(self):
        """Export selected preset to file."""
        QMessageBox.information(
            self, "Export Preset",
            "Preset export not yet implemented."
        )

    def _use_preset(self):
        """Use selected preset in generator."""
        current = self.preset_list.currentItem()
        if current:
            preset_id = current.data(Qt.ItemDataRole.UserRole)
            self.preset_selected.emit(preset_id)
            info(f"Selected preset for generator: {preset_id}")

    def _duplicate_preset(self):
        """Duplicate selected preset."""
        QMessageBox.information(
            self, "Duplicate Preset",
            "Preset duplication not yet implemented."
        )

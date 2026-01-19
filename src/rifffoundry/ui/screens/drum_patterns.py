"""Drum Patterns screen - import and manage drum patterns."""

from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QGroupBox, QFormLayout,
    QFrame, QMessageBox, QFileDialog, QSplitter, QProgressBar,
    QAbstractItemView
)
from PySide6.QtCore import Qt, Signal

from rifffoundry.core.models import Section, SectionRole, Event, EventType
from rifffoundry.drums.library import get_drum_library_manager
from rifffoundry.drums.patterns import DrumPattern, DrumStyle, PatternType, MIDI_TO_ELEMENT, DrumElement
from rifffoundry.playback import get_player, PlayerState
from rifffoundry.utils.debug_logger import info
from rifffoundry.utils.music_theory import GM_DRUM_MAP


class DrumPatternsScreen(QWidget):
    """Drum patterns management screen.

    Features:
    - Import drum MIDI files
    - View pattern library
    - See pattern details and statistics
    - Delete patterns
    """

    pattern_count_changed = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._manager = get_drum_library_manager()
        self._player = get_player()
        self._current_pattern: DrumPattern | None = None
        self._setup_ui()
        self._load_patterns()

    def _setup_ui(self):
        """Setup the drum patterns screen UI."""
        layout = QVBoxLayout(self)

        # Header
        header = QHBoxLayout()

        title = QLabel("Drum Patterns")
        title.setObjectName("titleLabel")
        header.addWidget(title)

        header.addStretch()

        self.btn_import_file = QPushButton("Import MIDI File")
        self.btn_import_file.clicked.connect(self._import_file)
        header.addWidget(self.btn_import_file)

        self.btn_import_dir = QPushButton("Import Folder")
        self.btn_import_dir.clicked.connect(self._import_directory)
        header.addWidget(self.btn_import_dir)

        self.btn_refresh = QPushButton("Refresh")
        self.btn_refresh.clicked.connect(self._load_patterns)
        header.addWidget(self.btn_refresh)

        layout.addLayout(header)

        # Info box
        info_box = QFrame()
        info_box.setObjectName("infoBox")
        info_layout = QVBoxLayout(info_box)
        info_layout.setContentsMargins(12, 8, 12, 8)

        info_label = QLabel(
            "Import drum MIDI files to build a pattern library. "
            "Patterns are analyzed and classified by style (standard, half-time, blast, etc.) "
            "and type (groove, fill). The drum generator will sample from your library."
        )
        info_label.setWordWrap(True)
        info_label.setObjectName("infoLabel")
        info_layout.addWidget(info_label)

        layout.addWidget(info_box)

        # Statistics bar
        stats_frame = QFrame()
        stats_layout = QHBoxLayout(stats_frame)
        stats_layout.setContentsMargins(0, 8, 0, 8)

        self.stats_label = QLabel("No patterns loaded")
        stats_layout.addWidget(self.stats_label)

        stats_layout.addStretch()

        layout.addWidget(stats_frame)

        # Main content
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left: Pattern list
        left_panel = QFrame()
        left_layout = QVBoxLayout(left_panel)

        left_layout.addWidget(QLabel("Pattern Library"))

        self.pattern_list = QListWidget()
        self.pattern_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.pattern_list.currentItemChanged.connect(self._on_pattern_selected)
        self.pattern_list.itemSelectionChanged.connect(self._on_selection_changed)
        left_layout.addWidget(self.pattern_list)

        splitter.addWidget(left_panel)

        # Right: Pattern details
        right_panel = QFrame()
        right_layout = QVBoxLayout(right_panel)

        # Info group
        info_group = QGroupBox("Pattern Info")
        info_grp_layout = QFormLayout(info_group)

        self.name_label = QLabel("-")
        info_grp_layout.addRow("Name:", self.name_label)

        self.source_label = QLabel("-")
        self.source_label.setWordWrap(True)
        info_grp_layout.addRow("Source:", self.source_label)

        self.bars_label = QLabel("-")
        info_grp_layout.addRow("Bars:", self.bars_label)

        self.time_sig_label = QLabel("-")
        info_grp_layout.addRow("Time Sig:", self.time_sig_label)

        self.bpm_label = QLabel("-")
        info_grp_layout.addRow("Tempo:", self.bpm_label)

        right_layout.addWidget(info_group)

        # Classification group
        class_group = QGroupBox("Classification")
        class_layout = QFormLayout(class_group)

        self.style_label = QLabel("-")
        class_layout.addRow("Style:", self.style_label)

        self.type_label = QLabel("-")
        class_layout.addRow("Type:", self.type_label)

        right_layout.addWidget(class_group)

        # Statistics group
        stats_group = QGroupBox("Statistics")
        stats_grp_layout = QFormLayout(stats_group)

        self.kick_density_label = QLabel("-")
        stats_grp_layout.addRow("Kick Density:", self.kick_density_label)

        self.snare_density_label = QLabel("-")
        stats_grp_layout.addRow("Snare Density:", self.snare_density_label)

        self.hihat_density_label = QLabel("-")
        stats_grp_layout.addRow("Hi-hat Density:", self.hihat_density_label)

        self.ghost_ratio_label = QLabel("-")
        stats_grp_layout.addRow("Ghost Ratio:", self.ghost_ratio_label)

        self.cymbal_variety_label = QLabel("-")
        stats_grp_layout.addRow("Cymbal Variety:", self.cymbal_variety_label)

        right_layout.addWidget(stats_group)

        # Grid visualization
        grid_group = QGroupBox("Pattern Grid (16ths)")
        grid_layout = QVBoxLayout(grid_group)

        self.kick_grid_label = QLabel("Kick:  -")
        self.kick_grid_label.setObjectName("monoLabel")
        grid_layout.addWidget(self.kick_grid_label)

        self.snare_grid_label = QLabel("Snare: -")
        self.snare_grid_label.setObjectName("monoLabel")
        grid_layout.addWidget(self.snare_grid_label)

        self.hihat_grid_label = QLabel("HiHat: -")
        self.hihat_grid_label.setObjectName("monoLabel")
        grid_layout.addWidget(self.hihat_grid_label)

        right_layout.addWidget(grid_group)

        right_layout.addStretch()

        # Playback controls
        playback_group = QGroupBox("Preview")
        playback_layout = QHBoxLayout(playback_group)

        self.btn_play = QPushButton("▶ Play")
        self.btn_play.setFixedWidth(80)
        self.btn_play.clicked.connect(self._play_pattern)
        self.btn_play.setEnabled(False)
        self.btn_play.setToolTip("Preview selected pattern")
        playback_layout.addWidget(self.btn_play)

        self.btn_stop = QPushButton("■ Stop")
        self.btn_stop.setFixedWidth(80)
        self.btn_stop.clicked.connect(self._stop_playback)
        self.btn_stop.setToolTip("Stop playback")
        playback_layout.addWidget(self.btn_stop)

        self.chk_loop = QPushButton("🔁")
        self.chk_loop.setFixedWidth(40)
        self.chk_loop.setCheckable(True)
        self.chk_loop.setChecked(True)
        self.chk_loop.setToolTip("Loop playback")
        self.chk_loop.clicked.connect(self._toggle_loop)
        playback_layout.addWidget(self.chk_loop)

        playback_layout.addStretch()

        right_layout.addWidget(playback_group)

        # Action buttons
        actions = QHBoxLayout()

        self.btn_delete = QPushButton("Delete")
        self.btn_delete.clicked.connect(self._delete_pattern)
        self.btn_delete.setEnabled(False)
        self.btn_delete.setToolTip("Delete selected pattern")
        actions.addWidget(self.btn_delete)

        self.btn_delete_selected = QPushButton("Delete Selected")
        self.btn_delete_selected.clicked.connect(self._delete_selected)
        self.btn_delete_selected.setEnabled(False)
        self.btn_delete_selected.setToolTip("Delete all selected patterns")
        actions.addWidget(self.btn_delete_selected)

        self.btn_clear_all = QPushButton("Clear All")
        self.btn_clear_all.clicked.connect(self._clear_all)
        self.btn_clear_all.setToolTip("Delete all patterns from library")
        actions.addWidget(self.btn_clear_all)

        right_layout.addLayout(actions)

        splitter.addWidget(right_panel)
        splitter.setSizes([300, 500])

        layout.addWidget(splitter)

    def _load_patterns(self):
        """Load patterns into list."""
        self.pattern_list.clear()
        self._clear_display()

        patterns = self._manager.list_patterns()

        # Group by style
        style_icons = {
            DrumStyle.STANDARD: "🥁",
            DrumStyle.HALF_TIME: "🐌",
            DrumStyle.DOUBLE_TIME: "⚡",
            DrumStyle.BLAST: "💥",
            DrumStyle.SYNCOPATED: "🎵",
            DrumStyle.UNKNOWN: "❓",
        }

        type_suffix = {
            PatternType.GROOVE: "",
            PatternType.FILL: " [Fill]",
            PatternType.INTRO: " [Intro]",
            PatternType.OUTRO: " [Outro]",
        }

        for pattern in patterns:
            item = QListWidgetItem()
            icon = style_icons.get(pattern.detected_style, "🥁")
            suffix = type_suffix.get(pattern.pattern_type, "")
            item.setText(f"{icon} {pattern.name}{suffix}")
            item.setData(Qt.ItemDataRole.UserRole, pattern.pattern_id)
            item.setToolTip(f"{pattern.detected_style.value} - {pattern.bars} bars")
            self.pattern_list.addItem(item)

        # Update stats
        stats = self._manager.get_statistics()
        self.stats_label.setText(
            f"Total: {stats['total_patterns']} patterns | "
            f"Grooves: {stats['by_type'].get('groove', 0)} | "
            f"Fills: {stats['by_type'].get('fill', 0)}"
        )

        self.pattern_count_changed.emit(len(patterns))
        info(f"Loaded {len(patterns)} drum patterns")

        # Reset button states
        self.btn_delete.setEnabled(False)
        self.btn_delete_selected.setEnabled(False)
        self.btn_play.setEnabled(False)
        self.btn_clear_all.setEnabled(len(patterns) > 0)
        self._current_pattern = None

    def _clear_display(self):
        """Clear the details display."""
        self.name_label.setText("-")
        self.source_label.setText("-")
        self.bars_label.setText("-")
        self.time_sig_label.setText("-")
        self.bpm_label.setText("-")
        self.style_label.setText("-")
        self.type_label.setText("-")
        self.kick_density_label.setText("-")
        self.snare_density_label.setText("-")
        self.hihat_density_label.setText("-")
        self.ghost_ratio_label.setText("-")
        self.cymbal_variety_label.setText("-")
        self.kick_grid_label.setText("Kick:  -")
        self.snare_grid_label.setText("Snare: -")
        self.hihat_grid_label.setText("HiHat: -")

    def _on_pattern_selected(self, current, previous):
        """Handle pattern selection."""
        if not current:
            self.btn_delete.setEnabled(False)
            self.btn_play.setEnabled(False)
            self._current_pattern = None
            return

        pattern_id = current.data(Qt.ItemDataRole.UserRole)
        pattern = self._manager.get_pattern(pattern_id)

        if pattern:
            self._display_pattern(pattern)
            self._current_pattern = pattern
            self.btn_delete.setEnabled(True)
            self.btn_play.setEnabled(True)

    def _on_selection_changed(self):
        """Handle selection change for multi-select."""
        selected_count = len(self.pattern_list.selectedItems())
        self.btn_delete_selected.setEnabled(selected_count > 1)

    def _display_pattern(self, pattern: DrumPattern):
        """Display pattern details."""
        self.name_label.setText(pattern.name)

        # Truncate source path for display
        source = pattern.source_file
        if len(source) > 50:
            source = "..." + source[-47:]
        self.source_label.setText(source)

        self.bars_label.setText(str(pattern.bars))
        self.time_sig_label.setText(f"{pattern.time_sig[0]}/{pattern.time_sig[1]}")
        bpm = pattern.bpm if hasattr(pattern, 'bpm') else 120
        self.bpm_label.setText(f"{bpm} BPM")

        # Style with emoji
        style_display = {
            DrumStyle.STANDARD: "🥁 Standard",
            DrumStyle.HALF_TIME: "🐌 Half-Time",
            DrumStyle.DOUBLE_TIME: "⚡ Double-Time",
            DrumStyle.BLAST: "💥 Blast Beat",
            DrumStyle.SYNCOPATED: "🎵 Syncopated",
            DrumStyle.UNKNOWN: "❓ Unknown",
        }
        self.style_label.setText(style_display.get(pattern.detected_style, "Unknown"))

        type_display = {
            PatternType.GROOVE: "Main Groove",
            PatternType.FILL: "Fill",
            PatternType.INTRO: "Intro",
            PatternType.OUTRO: "Outro",
        }
        self.type_label.setText(type_display.get(pattern.pattern_type, "Unknown"))

        # Statistics
        self.kick_density_label.setText(f"{pattern.kick_density:.1f} per bar")
        self.snare_density_label.setText(f"{pattern.snare_density:.1f} per bar")
        self.hihat_density_label.setText(f"{pattern.hihat_density:.1f} per bar")
        self.ghost_ratio_label.setText(f"{pattern.ghost_ratio:.0%}")
        self.cymbal_variety_label.setText(f"{pattern.cymbal_variety:.0%}")

        # Grid visualization
        def grid_to_str(grid: list[int], max_display: int = 32) -> str:
            if not grid:
                return "-"
            # Show x for hit, . for rest
            chars = ["x" if v else "." for v in grid[:max_display]]
            # Add bar lines every 16 steps
            result = ""
            for i, c in enumerate(chars):
                if i > 0 and i % 16 == 0:
                    result += "|"
                elif i > 0 and i % 4 == 0:
                    result += " "
                result += c
            return result

        self.kick_grid_label.setText(f"Kick:  {grid_to_str(pattern.kick_grid)}")
        self.snare_grid_label.setText(f"Snare: {grid_to_str(pattern.snare_grid)}")
        self.hihat_grid_label.setText(f"HiHat: {grid_to_str(pattern.hihat_grid)}")

    def _import_file(self):
        """Import a single MIDI file."""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Import Drum Pattern",
            "",
            "MIDI Files (*.mid *.midi);;All Files (*)"
        )

        if not file_path:
            return

        pattern = self._manager.import_file(file_path)

        if pattern:
            self._load_patterns()

            # Select the new pattern
            for i in range(self.pattern_list.count()):
                item = self.pattern_list.item(i)
                if item.data(Qt.ItemDataRole.UserRole) == pattern.pattern_id:
                    self.pattern_list.setCurrentItem(item)
                    break

            QMessageBox.information(
                self,
                "Import Successful",
                f"Imported: {pattern.name}\n"
                f"Style: {pattern.detected_style.value}\n"
                f"Type: {pattern.pattern_type.value}\n"
                f"Bars: {pattern.bars}"
            )
        else:
            QMessageBox.warning(
                self,
                "Import Failed",
                "Failed to import the MIDI file.\n"
                "Make sure it contains drum data (channel 10)."
            )

    def _import_directory(self):
        """Import all MIDI files from a directory."""
        dir_path = QFileDialog.getExistingDirectory(
            self,
            "Import Drum Patterns from Folder",
            "",
        )

        if not dir_path:
            return

        patterns = self._manager.import_directory(dir_path)

        self._load_patterns()

        if patterns:
            QMessageBox.information(
                self,
                "Import Complete",
                f"Imported {len(patterns)} drum patterns from:\n{dir_path}"
            )
        else:
            QMessageBox.warning(
                self,
                "No Patterns Found",
                "No valid drum MIDI files found in the selected folder."
            )

    def _delete_pattern(self):
        """Delete the selected pattern."""
        current = self.pattern_list.currentItem()
        if not current:
            return

        pattern_id = current.data(Qt.ItemDataRole.UserRole)
        pattern = self._manager.get_pattern(pattern_id)

        if not pattern:
            return

        reply = QMessageBox.question(
            self,
            "Delete Pattern?",
            f"Delete '{pattern.name}'?\nThis cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply != QMessageBox.StandardButton.Yes:
            return

        if self._manager.remove_pattern(pattern_id):
            self._load_patterns()
            QMessageBox.information(
                self,
                "Deleted",
                f"Pattern '{pattern.name}' has been deleted."
            )

    def _delete_selected(self):
        """Delete all selected patterns."""
        selected = self.pattern_list.selectedItems()
        if len(selected) < 2:
            return

        reply = QMessageBox.question(
            self,
            "Delete Selected Patterns?",
            f"Delete {len(selected)} selected patterns?\nThis cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply != QMessageBox.StandardButton.Yes:
            return

        deleted = 0
        for item in selected:
            pattern_id = item.data(Qt.ItemDataRole.UserRole)
            if self._manager.remove_pattern(pattern_id):
                deleted += 1

        self._load_patterns()
        QMessageBox.information(
            self,
            "Deleted",
            f"Deleted {deleted} patterns."
        )

    def _clear_all(self):
        """Clear all patterns from the library."""
        count = self.pattern_list.count()
        if count == 0:
            return

        reply = QMessageBox.question(
            self,
            "Clear All Patterns?",
            f"Delete ALL {count} patterns from the library?\n\n"
            "This cannot be undone!",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply != QMessageBox.StandardButton.Yes:
            return

        # Get all pattern IDs and delete them
        deleted = 0
        for i in range(self.pattern_list.count()):
            item = self.pattern_list.item(i)
            pattern_id = item.data(Qt.ItemDataRole.UserRole)
            if self._manager.remove_pattern(pattern_id):
                deleted += 1

        self._load_patterns()
        QMessageBox.information(
            self,
            "Cleared",
            f"Deleted {deleted} patterns."
        )

    def _play_pattern(self):
        """Play the selected pattern."""
        if not self._current_pattern:
            return

        # Convert pattern to Section for playback
        section = self._pattern_to_section(self._current_pattern)
        if not section:
            return

        # Use pattern's original BPM for authentic playback
        bpm = self._current_pattern.bpm if hasattr(self._current_pattern, 'bpm') else 120
        self._player.load_section(section, bpm)
        self._player.loop = self.chk_loop.isChecked()
        self._player.play()

        # Update button state
        self.btn_play.setText("▶ Playing...")
        info(f"Playing drum pattern: {self._current_pattern.name} @ {bpm} BPM")

    def _stop_playback(self):
        """Stop playback."""
        self._player.stop()
        self.btn_play.setText("▶ Play")

    def _toggle_loop(self):
        """Toggle loop mode."""
        self._player.loop = self.chk_loop.isChecked()

    def _pattern_to_section(self, pattern: DrumPattern) -> Section | None:
        """Convert a DrumPattern to a Section for playback.

        Args:
            pattern: DrumPattern to convert

        Returns:
            Section with drum events, or None if conversion fails
        """
        if not pattern or not pattern.hits:
            return None

        section = Section(
            section_id=f"preview_{pattern.pattern_id}",
            role=SectionRole.RIFF,
            bars=pattern.bars,
            time_sig=pattern.time_sig,
            steps_per_beat=4,  # 16th notes
        )

        # Map drum elements to GM MIDI notes
        element_to_midi = {
            DrumElement.KICK: 36,      # Bass Drum 1
            DrumElement.SNARE: 38,     # Acoustic Snare
            DrumElement.HI_HAT: 42,    # Closed Hi-Hat
            DrumElement.RIDE: 51,      # Ride Cymbal 1
            DrumElement.CRASH: 49,     # Crash Cymbal 1
            DrumElement.CHINA: 52,     # Chinese Cymbal
            DrumElement.TOM_HIGH: 50,  # High Tom
            DrumElement.TOM_MID: 47,   # Low-Mid Tom
            DrumElement.TOM_LOW: 43,   # High Floor Tom
        }

        steps_per_bar = section.steps_per_bar

        for hit in pattern.hits:
            midi_note = element_to_midi.get(hit.element)
            if midi_note is None:
                continue

            # Calculate bar and step
            bar = hit.step // steps_per_bar + 1
            step = hit.step % steps_per_bar

            # Ghost notes have lower velocity
            velocity = 60 if hit.is_ghost else hit.velocity

            event = Event(
                bar=bar,
                step=step,
                dur_steps=1,
                track="drums",
                event_type=EventType.NOTE,
                midi_note=midi_note,
                velocity=velocity,
                channel=9,  # GM drum channel
                tags={"ghost"} if hit.is_ghost else set(),
            )
            section.add_event(event)

        return section

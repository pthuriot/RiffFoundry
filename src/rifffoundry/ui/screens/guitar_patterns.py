"""Guitar Patterns screen - import and manage guitar riff patterns."""

from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QGroupBox, QFormLayout,
    QFrame, QMessageBox, QFileDialog, QSplitter, QProgressBar,
    QAbstractItemView
)
from PySide6.QtCore import Qt, Signal

from rifffoundry.core.models import Section, SectionRole, Event, EventType
from rifffoundry.patterns import (
    get_guitar_library_manager,
    RiffPattern, RiffStyle, RiffComplexity
)
from rifffoundry.playback import get_player, PlayerState
from rifffoundry.utils.debug_logger import info


class GuitarPatternsScreen(QWidget):
    """Guitar patterns management screen.

    Features:
    - Import guitar MIDI files
    - View pattern library
    - See pattern details, features, and statistics
    - Delete patterns
    """

    pattern_count_changed = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._manager = get_guitar_library_manager()
        self._player = get_player()
        self._current_pattern: RiffPattern | None = None
        self._setup_ui()
        self._load_patterns()

    def _setup_ui(self):
        """Setup the guitar patterns screen UI."""
        layout = QVBoxLayout(self)

        # Header
        header = QHBoxLayout()

        title = QLabel("Guitar Patterns")
        title.setObjectName("titleLabel")
        header.addWidget(title)

        header.addStretch()

        self.btn_import_file = QPushButton("Import MIDI File")
        self.btn_import_file.clicked.connect(self._import_file)
        header.addWidget(self.btn_import_file)

        self.btn_import_dir = QPushButton("Import Folder (Style)")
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
            "Import guitar MIDI files to build a pattern library. "
            "Files with 1+ bar of silence are automatically split into multiple riffs. "
            "Patterns are analyzed for style, rhythm, and interval characteristics. "
            "Import a folder to group all riffs as a single style."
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

        self.notes_label = QLabel("-")
        info_grp_layout.addRow("Notes:", self.notes_label)

        right_layout.addWidget(info_group)

        # Classification group
        class_group = QGroupBox("Classification")
        class_layout = QFormLayout(class_group)

        self.style_label = QLabel("-")
        class_layout.addRow("Style:", self.style_label)

        self.complexity_label = QLabel("-")
        class_layout.addRow("Complexity:", self.complexity_label)

        self.grouping_label = QLabel("-")
        class_layout.addRow("Grouping:", self.grouping_label)

        self.tags_label = QLabel("-")
        self.tags_label.setWordWrap(True)
        class_layout.addRow("Tags:", self.tags_label)

        right_layout.addWidget(class_group)

        # Statistics group
        stats_group = QGroupBox("Statistics")
        stats_grp_layout = QFormLayout(stats_group)

        self.density_label = QLabel("-")
        stats_grp_layout.addRow("Note Density:", self.density_label)

        self.rest_ratio_label = QLabel("-")
        stats_grp_layout.addRow("Rest Ratio:", self.rest_ratio_label)

        self.mute_ratio_label = QLabel("-")
        stats_grp_layout.addRow("Mute Ratio:", self.mute_ratio_label)

        self.syncopation_label = QLabel("-")
        stats_grp_layout.addRow("Syncopation:", self.syncopation_label)

        self.pitch_range_label = QLabel("-")
        stats_grp_layout.addRow("Pitch Range:", self.pitch_range_label)

        right_layout.addWidget(stats_group)

        # Token visualization group
        token_group = QGroupBox("Token Sequence")
        token_layout = QVBoxLayout(token_group)

        self.token_label = QLabel("-")
        self.token_label.setObjectName("monoLabel")
        self.token_label.setWordWrap(True)
        token_layout.addWidget(self.token_label)

        # Legend
        legend = QLabel("P=Pedal  F=Fretted  H=Accent  D=Dead  -=Rest")
        legend.setObjectName("legendLabel")
        token_layout.addWidget(legend)

        right_layout.addWidget(token_group)

        # Intervals group
        interval_group = QGroupBox("Top Intervals")
        interval_layout = QVBoxLayout(interval_group)

        self.intervals_label = QLabel("-")
        interval_layout.addWidget(self.intervals_label)

        right_layout.addWidget(interval_group)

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

        # Style icons
        style_icons = {
            RiffStyle.DJENT: "🎸",
            RiffStyle.GROOVE: "🎵",
            RiffStyle.THRASH: "⚡",
            RiffStyle.CHUG: "🔨",
            RiffStyle.MELODIC: "🎼",
            RiffStyle.BREAKDOWN: "💥",
            RiffStyle.AMBIENT: "🌙",
            RiffStyle.UNKNOWN: "❓",
        }

        complexity_suffix = {
            RiffComplexity.SIMPLE: "",
            RiffComplexity.MODERATE: " *",
            RiffComplexity.COMPLEX: " **",
        }

        for pattern in patterns:
            item = QListWidgetItem()
            icon = style_icons.get(pattern.detected_style, "🎸")
            suffix = complexity_suffix.get(pattern.complexity, "")
            item.setText(f"{icon} {pattern.name}{suffix}")
            item.setData(Qt.ItemDataRole.UserRole, pattern.pattern_id)
            item.setToolTip(f"{pattern.detected_style.value} - {pattern.bars} bars")
            self.pattern_list.addItem(item)

        # Update stats
        stats = self._manager.get_statistics()
        self.stats_label.setText(
            f"Total: {stats['total_patterns']} patterns | "
            f"Avg Density: {stats.get('avg_density', 0):.1f}/bar | "
            f"Avg Sync: {stats.get('avg_syncopation', 0):.0%}"
        )

        self.pattern_count_changed.emit(len(patterns))
        info(f"Loaded {len(patterns)} guitar patterns")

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
        self.notes_label.setText("-")
        self.style_label.setText("-")
        self.complexity_label.setText("-")
        self.grouping_label.setText("-")
        self.tags_label.setText("-")
        self.density_label.setText("-")
        self.rest_ratio_label.setText("-")
        self.mute_ratio_label.setText("-")
        self.syncopation_label.setText("-")
        self.pitch_range_label.setText("-")
        self.token_label.setText("-")
        self.intervals_label.setText("-")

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

    def _display_pattern(self, pattern: RiffPattern):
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
        self.notes_label.setText(str(len(pattern.notes)))

        # Style with emoji
        style_display = {
            RiffStyle.DJENT: "🎸 Djent",
            RiffStyle.GROOVE: "🎵 Groove",
            RiffStyle.THRASH: "⚡ Thrash",
            RiffStyle.CHUG: "🔨 Chug",
            RiffStyle.MELODIC: "🎼 Melodic",
            RiffStyle.BREAKDOWN: "💥 Breakdown",
            RiffStyle.AMBIENT: "🌙 Ambient",
            RiffStyle.UNKNOWN: "❓ Unknown",
        }
        self.style_label.setText(style_display.get(pattern.detected_style, "Unknown"))

        complexity_display = {
            RiffComplexity.SIMPLE: "Simple",
            RiffComplexity.MODERATE: "Moderate",
            RiffComplexity.COMPLEX: "Complex",
        }
        self.complexity_label.setText(complexity_display.get(pattern.complexity, "Unknown"))

        self.grouping_label.setText(pattern.grouping_signature or "-")

        # Tags
        tags = ", ".join(pattern.tags) if pattern.tags else "-"
        self.tags_label.setText(tags)

        # Statistics
        self.density_label.setText(f"{pattern.note_density:.1f} per bar")
        self.rest_ratio_label.setText(f"{pattern.rest_ratio:.0%}")
        self.mute_ratio_label.setText(f"{pattern.mute_ratio:.0%}")
        self.syncopation_label.setText(f"{pattern.syncopation_score:.0%}")
        self.pitch_range_label.setText(f"{pattern.pitch_range} semitones")

        # Token sequence (format for display)
        if pattern.token_sequence:
            # Add visual bar separators and spacing
            bars = pattern.token_sequence.split("|")
            formatted_bars = []
            for bar in bars:
                # Add spaces every 4 chars for readability
                spaced = " ".join(bar[i:i+4] for i in range(0, len(bar), 4))
                formatted_bars.append(spaced)
            self.token_label.setText(" | ".join(formatted_bars))
        else:
            self.token_label.setText("-")

        # Top intervals
        if pattern.interval_histogram:
            sorted_intervals = sorted(
                pattern.interval_histogram.items(),
                key=lambda x: x[1],
                reverse=True
            )[:5]
            # Handle both int and str keys
            interval_strs = []
            for i, c in sorted_intervals:
                if isinstance(i, int):
                    interval_strs.append(f"{i:+d}: {c}")
                else:
                    interval_strs.append(f"{i}: {c}")
            self.intervals_label.setText("  ".join(interval_strs))
        else:
            self.intervals_label.setText("-")

    def _import_file(self):
        """Import a single MIDI file."""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Import Guitar Pattern",
            "",
            "MIDI Files (*.mid *.midi);;All Files (*)"
        )

        if not file_path:
            return

        patterns = self._manager.import_file(file_path)

        if patterns:
            self._load_patterns()

            # Select the first new pattern
            for i in range(self.pattern_list.count()):
                item = self.pattern_list.item(i)
                if item.data(Qt.ItemDataRole.UserRole) == patterns[0].pattern_id:
                    self.pattern_list.setCurrentItem(item)
                    break

            QMessageBox.information(
                self,
                "Import Successful",
                f"Imported {len(patterns)} riff(s) from file:\n\n"
                + "\n".join(f"- {p.name} ({p.detected_style.value})" for p in patterns[:5])
                + (f"\n... and {len(patterns) - 5} more" if len(patterns) > 5 else "")
            )
        else:
            QMessageBox.warning(
                self,
                "Import Failed",
                "Failed to import the MIDI file.\n"
                "Make sure it contains guitar/melody data."
            )

    def _import_directory(self):
        """Import all MIDI files from a directory as a style."""
        dir_path = QFileDialog.getExistingDirectory(
            self,
            "Import Guitar Patterns from Folder",
            "",
        )

        if not dir_path:
            return

        # Use folder name as style name
        style_name = Path(dir_path).name

        patterns = self._manager.import_directory(dir_path, style_name)

        self._load_patterns()

        if patterns:
            QMessageBox.information(
                self,
                "Import Complete",
                f"Imported {len(patterns)} guitar patterns from:\n{dir_path}\n\n"
                f"Tagged as style: '{style_name}'"
            )
        else:
            QMessageBox.warning(
                self,
                "No Patterns Found",
                "No valid guitar MIDI files found in the selected folder."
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
        info(f"Playing guitar pattern: {self._current_pattern.name} @ {bpm} BPM")

    def _stop_playback(self):
        """Stop playback."""
        self._player.stop()
        self.btn_play.setText("▶ Play")

    def _toggle_loop(self):
        """Toggle loop mode."""
        self._player.loop = self.chk_loop.isChecked()

    def _pattern_to_section(self, pattern: RiffPattern) -> Section | None:
        """Convert a RiffPattern to a Section for playback.

        Args:
            pattern: RiffPattern to convert

        Returns:
            Section with guitar events, or None if conversion fails
        """
        if not pattern or not pattern.notes:
            return None

        section = Section(
            section_id=f"preview_{pattern.pattern_id}",
            role=SectionRole.RIFF,
            bars=pattern.bars,
            time_sig=pattern.time_sig,
            steps_per_beat=4,  # 16th notes
        )

        steps_per_bar = section.steps_per_bar

        for note in pattern.notes:
            # Skip dead notes for playback (they're visual only)
            if note.is_dead:
                continue

            # Calculate bar and step
            bar = note.step // steps_per_bar + 1
            step = note.step % steps_per_bar

            # Build tags
            tags = set()
            if note.is_muted:
                tags.add("muted")
            if note.is_accent:
                tags.add("accent")
            if note.is_harmonic:
                tags.add("harmonic")

            event = Event(
                bar=bar,
                step=step,
                dur_steps=note.duration_steps,
                track="gtr_od_l",
                event_type=EventType.NOTE,
                midi_note=note.midi_note,
                velocity=note.velocity,
                channel=0,
                tags=tags,
            )
            section.add_event(event)

            # Add stereo double for right channel
            event_r = event.clone(track="gtr_od_r", channel=1)
            section.add_event(event_r)

        return section

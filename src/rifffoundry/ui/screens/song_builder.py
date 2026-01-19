"""Song Builder screen - build full songs from sections."""

from random import Random

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QComboBox, QSpinBox,
    QGroupBox, QFormLayout, QSplitter, QFrame, QProgressBar,
    QFileDialog, QMessageBox
)
from PySide6.QtCore import Qt, Signal, QTimer

from rifffoundry.core.models import Song
from rifffoundry.core.params import SongParams, TUNING_PRESETS
from rifffoundry.generators.registry import get_default_registry
from rifffoundry.generators.templates import load_default_templates
from rifffoundry.drums.drums_locked import DrumsLockedGenerator, DrumConfig
from rifffoundry.export.midi_export import export_song_to_midi
from rifffoundry.playback import get_player
from rifffoundry.utils.seed import random_seed
from rifffoundry.utils.paths import get_exports_dir
from rifffoundry.utils.debug_logger import info, LoggedOperation
from rifffoundry.ui.widgets import TransportWidget, TabViewerWidget


class SongBuilderScreen(QWidget):
    """Song builder for creating full songs.

    Features:
    - Select structure template
    - Generate full song
    - Arrange sections
    - Export complete song
    """

    # Signal for thread-safe UI updates from player callbacks
    position_changed = Signal(int, int)  # bar, step

    def __init__(self, parent=None):
        super().__init__(parent)

        self._templates = load_default_templates()
        self._registry = get_default_registry()
        self._drum_gen = DrumsLockedGenerator()
        self._player = get_player()
        self._current_song = None
        self._current_tuning_name = "Drop C"
        self._song_loaded_for_playback = False

        self._setup_ui()
        self._setup_player_callbacks()

    def _setup_ui(self):
        """Setup the song builder UI."""
        layout = QVBoxLayout(self)

        # Header
        header = QHBoxLayout()

        title = QLabel("Song Builder")
        title.setObjectName("titleLabel")
        header.addWidget(title)

        header.addStretch()

        layout.addLayout(header)

        # Vertical splitter for main content and tab viewer
        main_splitter = QSplitter(Qt.Orientation.Vertical)

        # Top: Settings and structure
        top_splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left: Settings
        left_panel = self._create_settings_panel()
        top_splitter.addWidget(left_panel)

        # Right: Song structure
        right_panel = self._create_structure_panel()
        top_splitter.addWidget(right_panel)

        top_splitter.setSizes([350, 650])
        main_splitter.addWidget(top_splitter)

        # Bottom: Tab viewer and transport
        bottom_panel = QFrame()
        bottom_layout = QVBoxLayout(bottom_panel)
        bottom_layout.setContentsMargins(0, 0, 0, 0)

        # Tab viewer
        self.tab_viewer = TabViewerWidget()
        bottom_layout.addWidget(self.tab_viewer)

        # Transport controls
        self.transport = TransportWidget()
        bottom_layout.addWidget(self.transport)

        main_splitter.addWidget(bottom_panel)
        main_splitter.setSizes([400, 250])

        layout.addWidget(main_splitter)

    def _create_settings_panel(self) -> QWidget:
        """Create settings panel."""
        panel = QFrame()
        panel.setFrameShape(QFrame.Shape.StyledPanel)
        panel.setMaximumWidth(400)
        layout = QVBoxLayout(panel)

        # Template selection
        template_group = QGroupBox("Structure Template")
        template_group.setToolTip("Choose a song structure template that defines the section order")
        template_layout = QVBoxLayout(template_group)

        self.template_combo = QComboBox()
        self.template_combo.setToolTip("Templates define section flow: Intro → Verse → Chorus → etc.")
        for tid, template in self._templates.items():
            self.template_combo.addItem(f"{tid}: {template.name}", tid)
        self.template_combo.currentIndexChanged.connect(self._on_template_changed)
        template_layout.addWidget(self.template_combo)

        self.template_desc = QLabel()
        self.template_desc.setWordWrap(True)
        template_layout.addWidget(self.template_desc)

        layout.addWidget(template_group)

        # Song settings
        settings_group = QGroupBox("Song Settings")
        settings_group.setToolTip("Configure global song parameters")
        settings_layout = QFormLayout(settings_group)

        self.bpm_spin = QSpinBox()
        self.bpm_spin.setRange(60, 300)
        self.bpm_spin.setValue(140)
        self.bpm_spin.setToolTip("Song tempo in beats per minute")
        settings_layout.addRow("BPM:", self.bpm_spin)

        self.tuning_combo = QComboBox()
        self.tuning_combo.addItems(list(TUNING_PRESETS.keys()))
        self.tuning_combo.setCurrentText("Drop C")
        self.tuning_combo.setToolTip("Guitar tuning for all sections")
        settings_layout.addRow("Tuning:", self.tuning_combo)

        self.seed_spin = QSpinBox()
        self.seed_spin.setRange(0, 999999999)
        self.seed_spin.setValue(random_seed())
        self.seed_spin.setToolTip("Master seed - same seed generates identical song")
        settings_layout.addRow("Seed:", self.seed_spin)

        layout.addWidget(settings_group)

        # Spacer
        layout.addStretch()

        # Progress
        self.progress = QProgressBar()
        self.progress.setVisible(False)
        layout.addWidget(self.progress)

        # Generate button
        self.btn_generate = QPushButton("Generate Song")
        self.btn_generate.setObjectName("generateButton")
        self.btn_generate.setMinimumHeight(50)
        self.btn_generate.setToolTip("Generate a complete song using the selected template")
        self.btn_generate.clicked.connect(self._generate_song)
        layout.addWidget(self.btn_generate)

        # Update description
        self._on_template_changed()

        return panel

    def _create_structure_panel(self) -> QWidget:
        """Create structure view panel."""
        panel = QFrame()
        panel.setFrameShape(QFrame.Shape.StyledPanel)
        layout = QVBoxLayout(panel)

        # Section list
        layout.addWidget(QLabel("Song Sections"))

        self.section_list = QListWidget()
        self.section_list.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self.section_list.setToolTip("Click a section to preview in tab viewer. Drag to reorder.")
        self.section_list.currentRowChanged.connect(self._on_section_selected)
        layout.addWidget(self.section_list)

        # Actions
        actions = QHBoxLayout()

        self.btn_regenerate = QPushButton("Regenerate Section")
        self.btn_regenerate.setEnabled(False)
        self.btn_regenerate.setToolTip("Generate a new version of the selected section")
        self.btn_regenerate.clicked.connect(self._regenerate_section)
        actions.addWidget(self.btn_regenerate)

        self.btn_remove = QPushButton("Remove Section")
        self.btn_remove.setEnabled(False)
        self.btn_remove.setToolTip("Remove the selected section from the song")
        actions.addWidget(self.btn_remove)

        actions.addStretch()

        self.btn_export = QPushButton("Export Song")
        self.btn_export.setEnabled(False)
        self.btn_export.setToolTip("Export the complete song as a MIDI file")
        self.btn_export.clicked.connect(self._export_song)
        actions.addWidget(self.btn_export)

        layout.addLayout(actions)

        return panel

    def _setup_player_callbacks(self):
        """Setup player callbacks for synchronized playback."""
        # Connect signal (thread-safe way to update UI from player thread)
        self.position_changed.connect(self._on_position_changed)

        # Set player callbacks
        self._player.set_callbacks(
            on_position=self._player_position_callback,
            on_state=self._player_state_callback,
        )

    def _player_position_callback(self, bar: int, step: int):
        """Called from player thread when position changes."""
        # Emit signal for thread-safe UI update
        self.position_changed.emit(bar, step)

    def _player_state_callback(self, state):
        """Called from player thread when state changes."""
        pass  # State updates handled by transport widget

    def _on_position_changed(self, bar: int, step: int):
        """Handle position change on UI thread.

        Args:
            bar: Absolute bar position in song (1-based)
            step: Step within bar (0-based)
        """
        if not self._current_song:
            return

        # Find which section contains the current bar
        boundaries = self._player.section_boundaries
        current_section_idx = -1
        section_start_bar = 1

        for i, (start_bar, end_bar, _) in enumerate(boundaries):
            if start_bar <= bar <= end_bar:
                current_section_idx = i
                section_start_bar = start_bar
                break

        if current_section_idx < 0:
            return

        # If section changed, update the tab viewer and list selection
        if self.section_list.currentRow() != current_section_idx:
            # Block signals to avoid triggering section selection callback
            self.section_list.blockSignals(True)
            self.section_list.setCurrentRow(current_section_idx)
            self.section_list.blockSignals(False)

            # Load new section into tab viewer
            if current_section_idx < len(self._current_song.sections):
                section = self._current_song.sections[current_section_idx]
                tuning = TUNING_PRESETS.get(self._current_tuning_name, TUNING_PRESETS["Drop C"])
                self.tab_viewer.set_section(section, tuning)

        # Convert absolute bar to section-relative bar for tab viewer
        relative_bar = bar - section_start_bar + 1

        # Update tab viewer playhead position (section-relative)
        self.tab_viewer.set_playhead_position(relative_bar, step)

    def _on_template_changed(self):
        """Handle template selection change."""
        tid = self.template_combo.currentData()
        template = self._templates.get(tid)

        if template:
            self.template_desc.setText(
                f"{template.description}\n\n"
                f"Sections: {' → '.join(s.role for s in template.slots)}"
            )

    def _generate_song(self):
        """Generate a full song."""
        tid = self.template_combo.currentData()
        template = self._templates.get(tid)

        if not template:
            return

        # Stop any current playback and reset song loaded flag
        self._player.stop()
        self._song_loaded_for_playback = False

        seed = self.seed_spin.value()
        bpm = self.bpm_spin.value()
        self._current_tuning_name = self.tuning_combo.currentText()
        tuning = TUNING_PRESETS.get(self._current_tuning_name, TUNING_PRESETS["Drop C"])

        info(f"Generating song: template={tid}, seed={seed}, bpm={bpm}")

        # Setup progress
        self.progress.setVisible(True)
        self.progress.setMaximum(len(template.slots))
        self.progress.setValue(0)
        self.btn_generate.setEnabled(False)
        self.section_list.clear()

        # Create song
        self._current_song = Song(
            song_id=f"song_{seed}",
            name=f"Generated Song {seed}",
            seed=seed,
            bpm=bpm,
            tuning=tuning,
            structure_template_id=tid,
        )

        # Queue generation
        self._gen_queue = {
            "template": template,
            "seed": seed,
            "bpm": bpm,
            "tuning": tuning,
            "current": 0,
        }

        QTimer.singleShot(10, self._generate_next_section)

    def _generate_next_section(self):
        """Generate next section in queue."""
        q = self._gen_queue
        template = q["template"]

        if q["current"] >= len(template.slots):
            self._finish_song_generation()
            return

        slot = template.slots[q["current"]]
        section_seed = q["seed"] + q["current"] * 1000

        with LoggedOperation(f"Generate {slot.role}", "SongBuilder"):
            rng = Random(section_seed)
            params = SongParams(
                seed=section_seed,
                bpm=q["bpm"],
                tuning=q["tuning"],
            )

            result = self._registry.generate(params, slot, None, rng)

            if result:
                section = result.section
                # Configure drums based on section role
                drum_config = self._get_drum_config_for_role(slot.role)
                self._drum_gen.set_config(drum_config)
                self._drum_gen.add_to_section(section, rng)
                self._current_song.add_section(section)

                # Add to list
                item = QListWidgetItem()
                item.setText(f"{q['current']+1}. {section.role.value} - {section.bars} bars")
                self.section_list.addItem(item)

        q["current"] += 1
        self.progress.setValue(q["current"])

        QTimer.singleShot(1, self._generate_next_section)

    def _finish_song_generation(self):
        """Finish song generation."""
        self.progress.setVisible(False)
        self.btn_generate.setEnabled(True)
        self.btn_export.setEnabled(True)
        self.btn_regenerate.setEnabled(True)

        # Load full song into player for playback
        self._player.load_song(self._current_song)
        self._song_loaded_for_playback = True

        # Select first section to display in tab viewer
        if self.section_list.count() > 0:
            self.section_list.setCurrentRow(0)

        info(f"Song generated: {self._current_song.total_bars} total bars")

    def _regenerate_section(self):
        """Regenerate selected section."""
        row = self.section_list.currentRow()
        if row < 0 or not self._current_song:
            return

        QMessageBox.information(
            self, "Regenerate",
            "Section regeneration not yet implemented."
        )

    def _export_song(self):
        """Export the generated song."""
        if not self._current_song:
            return

        default_name = f"song_{self._current_song.seed}.mid"
        default_dir = str(get_exports_dir())

        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Song",
            f"{default_dir}/{default_name}",
            "MIDI Files (*.mid)"
        )

        if path:
            export_song_to_midi(self._current_song, path)
            info(f"Exported song: {path}")
            QMessageBox.information(
                self, "Export Complete",
                f"Song exported to:\n{path}"
            )

    def _on_section_selected(self, row: int) -> None:
        """Handle section selection in the list.

        When a section is selected:
        - Display it in the tab viewer
        - If playback starts, play from this section to end of song
        """
        if row < 0 or not self._current_song:
            self.tab_viewer.clear()
            return

        if row >= len(self._current_song.sections):
            return

        section = self._current_song.sections[row]
        tuning = TUNING_PRESETS.get(self._current_tuning_name, TUNING_PRESETS["Drop C"])

        # Update tab viewer to show this section
        self.tab_viewer.set_section(section, tuning)

        # If song is loaded, seek to this section start (for when play is pressed)
        if self._song_loaded_for_playback:
            self._player.seek_to_section(row)

    def _get_selected_section(self):
        """Get the currently selected section."""
        row = self.section_list.currentRow()
        if row < 0 or not self._current_song:
            return None
        if row >= len(self._current_song.sections):
            return None
        return self._current_song.sections[row]

    def _get_drum_config_for_role(self, role: str) -> DrumConfig:
        """Get drum configuration appropriate for a section role.

        Args:
            role: Section role (VERSE, CHORUS, BREAKDOWN, etc.)

        Returns:
            DrumConfig suited for the section type
        """
        role_upper = role.upper()

        if role_upper in ("BREAKDOWN", "BRIDGE"):
            # Breakdowns: half-time, heavy
            return DrumConfig(
                style="half_time",
                kick_follow_probability=0.85,
                half_time=True,
                cymbal_density=0.5,
                ghost_probability=0.35,
                fill_probability=0.4,
                china_probability=0.15,
            )
        elif role_upper in ("CHORUS", "HOOK"):
            # Choruses: driving, full
            return DrumConfig(
                style="standard",
                kick_follow_probability=0.75,
                cymbal_density=0.7,
                ghost_probability=0.25,
                fill_probability=0.35,
                china_probability=0.2,
            )
        elif role_upper in ("INTRO", "OUTRO"):
            # Intro/Outro: sparser, building
            return DrumConfig(
                style="standard",
                kick_follow_probability=0.6,
                cymbal_density=0.4,
                ghost_probability=0.2,
                fill_probability=0.25,
                china_probability=0.1,
            )
        elif role_upper == "VERSE":
            # Verses: tight, syncopated
            return DrumConfig(
                style="syncopated",
                kick_follow_probability=0.85,
                cymbal_density=0.45,
                ghost_probability=0.3,
                fill_probability=0.25,
                china_probability=0.2,
            )
        elif role_upper == "PRECHORUS":
            # Pre-chorus: building energy
            return DrumConfig(
                style="double_time",
                kick_follow_probability=0.8,
                double_time=True,
                cymbal_density=0.6,
                ghost_probability=0.15,
                fill_probability=0.45,
                china_probability=0.25,
            )
        else:
            # Default: standard rock
            return DrumConfig()

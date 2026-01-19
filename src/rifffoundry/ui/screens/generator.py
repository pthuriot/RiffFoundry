"""Generator screen - main riff generation interface."""

import json
from pathlib import Path
from random import Random

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QGroupBox, QLabel, QComboBox, QSpinBox, QDoubleSpinBox,
    QPushButton, QScrollArea, QFrame, QSplitter, QFileDialog,
    QListWidget, QListWidgetItem, QSlider, QCheckBox, QLineEdit,
    QMessageBox, QProgressBar
)
from PySide6.QtCore import Qt, Signal, QTimer

from rifffoundry.core.models import Preset
from rifffoundry.core.params import SongParams, Slot, TUNING_PRESETS
from rifffoundry.generators.registry import get_default_registry
from rifffoundry.generators.templates import load_default_templates
from rifffoundry.drums.drums_locked import DrumsLockedGenerator, DrumConfig
from rifffoundry.export.midi_export import export_section_to_midi
from rifffoundry.export.tab_export import TabExporter
from rifffoundry.playback import get_player, PlayerState
from rifffoundry.patterns.library import get_guitar_library_manager, get_bass_library_manager
from rifffoundry.drums.library import get_drum_library_manager
from rifffoundry.style.stylepack import build_stylepack_from_library, build_stylepack_from_all_libraries
from rifffoundry.ui.widgets.transport import TransportWidget
from rifffoundry.ui.widgets.tab_viewer import TabViewerWidget
from rifffoundry.utils.seed import random_seed
from rifffoundry.utils.config import get_gui_settings, get_config_manager
from rifffoundry.utils.paths import get_exports_dir
from rifffoundry.utils.debug_logger import info, debug, LoggedOperation, log_generation


class GeneratorScreen(QWidget):
    """Main generation screen.

    Layout:
    +------------------+------------------------+
    |  Controls        |  Generated Takes       |
    |  - Preset        |  (scrollable list)     |
    |  - Tempo         |                        |
    |  - Bars          |  [Take 1] [Take 2]     |
    |  - Tuning        |  [Take 3] [Take 4]     |
    |  - Parameters    |                        |
    +------------------+------------------------+
    |  [Generate]      |                        |
    +------------------+------------------------+
    """

    # Signals
    status_message = Signal(str)
    seed_changed = Signal(int)
    bpm_changed = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)

        self._current_seed = random_seed()
        self._generated_takes = []  # List of (seed, section) tuples
        self._registry = get_default_registry()
        self._drum_gen = DrumsLockedGenerator()

        # Build style pack from guitar library for generation guidance
        self._style_pack = self._build_style_pack()

        self._setup_ui()
        self._load_settings()
        self._connect_signals()

    def _build_style_pack(self):
        """Build style pack from all pattern libraries (guitar, bass, drums).

        Returns StylePack or None if all libraries are empty.
        """
        try:
            # Load all three libraries
            guitar_lib = None
            bass_lib = None
            drum_lib = None

            try:
                guitar_manager = get_guitar_library_manager()
                guitar_lib = guitar_manager.library
            except Exception as e:
                debug(f"Could not load guitar library: {e}")

            try:
                bass_manager = get_bass_library_manager()
                bass_lib = bass_manager.library
            except Exception as e:
                debug(f"Could not load bass library: {e}")

            try:
                drum_manager = get_drum_library_manager()
                drum_lib = drum_manager.library
            except Exception as e:
                debug(f"Could not load drum library: {e}")

            # Check if we have any patterns
            total = 0
            if guitar_lib and hasattr(guitar_lib, 'patterns'):
                total += len(guitar_lib.patterns)
            if bass_lib and hasattr(bass_lib, 'patterns'):
                total += len(bass_lib.patterns)
            if drum_lib and hasattr(drum_lib, 'patterns'):
                total += len(drum_lib.patterns)

            if total == 0:
                debug("No patterns in any library, style pack not built")
                return None

            # Build combined style pack
            style_pack = build_stylepack_from_all_libraries(
                guitar_library=guitar_lib,
                bass_library=bass_lib,
                drum_library=drum_lib,
                name="Combined Style"
            )
            info(f"Built style pack from {total} patterns (guitar + bass + drums)")
            return style_pack

        except Exception as e:
            debug(f"Could not build style pack: {e}")
            return None

    def refresh_style_pack(self):
        """Rebuild style pack from current library.

        Call this after importing new patterns.
        """
        self._style_pack = self._build_style_pack()
        self._update_style_pack_status()

    def _update_style_pack_status(self):
        """Update the style pack status label."""
        if not hasattr(self, 'style_pack_status'):
            return

        if self._style_pack and self._style_pack.reference_count > 0:
            self.style_pack_status.setText(
                f"Built from {self._style_pack.reference_count} patterns"
            )
            self.style_pack_status.setStyleSheet("color: #4CAF50;")  # Green
        else:
            self.style_pack_status.setText("No patterns loaded")
            self.style_pack_status.setStyleSheet("color: #FF9800;")  # Orange

    def _rebuild_style_pack(self):
        """Handler for rebuild button."""
        self.refresh_style_pack()
        if self._style_pack and self._style_pack.reference_count > 0:
            self.status_message.emit(
                f"Style pack rebuilt from {self._style_pack.reference_count} patterns"
            )
        else:
            self.status_message.emit("No guitar patterns in library to build style pack")

    def _get_active_style_pack(self):
        """Get style pack if enabled, else None."""
        if hasattr(self, 'use_style_pack') and not self.use_style_pack.isChecked():
            return None
        return self._style_pack

    def _get_style_blend(self) -> float:
        """Get current style blend value (0.0 to 1.0)."""
        if hasattr(self, 'style_blend_slider'):
            return self.style_blend_slider.value() / 100.0
        return 0.4  # Default

    def _setup_ui(self):
        """Setup the generator screen UI."""
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)

        # Create splitter for resizable panels
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left panel: Controls
        left_panel = self._create_controls_panel()
        splitter.addWidget(left_panel)

        # Right panel: Results
        right_panel = self._create_results_panel()
        splitter.addWidget(right_panel)

        # Set initial sizes (30% left, 70% right)
        splitter.setSizes([350, 850])

        layout.addWidget(splitter)

    def _create_controls_panel(self) -> QWidget:
        """Create the left controls panel."""
        panel = QFrame()
        panel.setFrameShape(QFrame.Shape.StyledPanel)
        panel.setMaximumWidth(400)
        layout = QVBoxLayout(panel)

        # Preset selector
        preset_group = QGroupBox("Preset")
        preset_group.setToolTip("Select a generation preset that defines rhythm patterns and note choices")
        preset_layout = QVBoxLayout(preset_group)

        self.preset_combo = QComboBox()
        self.preset_combo.setToolTip(
            "Built-in presets with unique drum styles:\n"
            "• Djent Tension 3-3-2: Syncopated drums, tight feel\n"
            "• Groove Half-Time: Half-time drums, snare on 3\n"
            "• Odd-Group Chaos: Double-time, busy cymbals\n"
            "• Thall Polyrhythmic: Syncopated, sparse cymbals\n"
            "• Blast Assault: Blast beats, extreme intensity"
        )
        self._populate_presets()
        preset_layout.addWidget(self.preset_combo)

        layout.addWidget(preset_group)

        # Timing controls
        timing_group = QGroupBox("Timing")
        timing_group.setToolTip("Configure tempo and length of generated riffs")
        timing_layout = QGridLayout(timing_group)

        timing_layout.addWidget(QLabel("Tempo:"), 0, 0)
        self.tempo_spin = QSpinBox()
        self.tempo_spin.setRange(60, 300)
        self.tempo_spin.setValue(140)
        self.tempo_spin.setSuffix(" BPM")
        self.tempo_spin.setToolTip("Playback tempo in beats per minute (60-300 BPM)")
        timing_layout.addWidget(self.tempo_spin, 0, 1)

        timing_layout.addWidget(QLabel("Bars:"), 1, 0)
        self.bars_spin = QSpinBox()
        self.bars_spin.setRange(1, 32)
        self.bars_spin.setValue(4)
        self.bars_spin.setToolTip("Length of generated riff in bars (1-32)")
        timing_layout.addWidget(self.bars_spin, 1, 1)

        timing_layout.addWidget(QLabel("Time Sig:"), 2, 0)
        self.time_sig_combo = QComboBox()
        self.time_sig_combo.addItems([
            "4/4", "3/4", "6/8", "7/8", "5/4", "6/4", "7/4", "5/8"
        ])
        self.time_sig_combo.setCurrentText("4/4")
        self.time_sig_combo.setToolTip(
            "Time signature for generation:\n"
            "• 4/4 - Standard rock/metal\n"
            "• 3/4 - Waltz feel\n"
            "• 6/8 - Compound duple (shuffle)\n"
            "• 7/8 - Odd meter (prog)\n"
            "• 5/4 - Odd meter (prog)"
        )
        timing_layout.addWidget(self.time_sig_combo, 2, 1)

        timing_layout.addWidget(QLabel("Role:"), 3, 0)
        self.role_combo = QComboBox()
        self.role_combo.addItems([
            "RIFF", "VERSE", "CHORUS", "BREAKDOWN", "INTRO", "OUTRO", "BRIDGE"
        ])
        self.role_combo.setToolTip("Section type - affects energy level and pattern complexity")
        timing_layout.addWidget(self.role_combo, 3, 1)

        layout.addWidget(timing_group)

        # Tuning controls
        tuning_group = QGroupBox("Tuning")
        tuning_group.setToolTip("Guitar tuning determines the lowest note and tab display")
        tuning_layout = QVBoxLayout(tuning_group)

        self.tuning_combo = QComboBox()
        self.tuning_combo.addItems(list(TUNING_PRESETS.keys()))
        self.tuning_combo.setCurrentText("Drop C")
        self.tuning_combo.setToolTip("Drop C is standard for modern metal/djent. Drop A/B for heavier tones.")
        tuning_layout.addWidget(self.tuning_combo)

        layout.addWidget(tuning_group)

        # Seed controls
        seed_group = QGroupBox("Seed")
        seed_group.setToolTip("Seed controls randomness - same seed = same riff")
        seed_layout = QHBoxLayout(seed_group)

        self.seed_edit = QLineEdit()
        self.seed_edit.setPlaceholderText("Random")
        self.seed_edit.setToolTip("Enter a specific seed to reproduce a riff, or leave empty for random")
        seed_layout.addWidget(self.seed_edit)

        self.btn_randomize = QPushButton("🎲")
        self.btn_randomize.setMaximumWidth(40)
        self.btn_randomize.setToolTip("Generate a new random seed")
        self.btn_randomize.clicked.connect(self._randomize_seed)
        seed_layout.addWidget(self.btn_randomize)

        layout.addWidget(seed_group)

        # Generation controls
        gen_group = QGroupBox("Generation")
        gen_group.setToolTip("Configure batch generation settings")
        gen_layout = QGridLayout(gen_group)

        gen_layout.addWidget(QLabel("Count:"), 0, 0)
        self.count_spin = QSpinBox()
        self.count_spin.setRange(1, 50)
        self.count_spin.setValue(8)
        self.count_spin.setToolTip("Number of riff variations to generate (1-50)")
        gen_layout.addWidget(self.count_spin, 0, 1)

        self.include_drums = QCheckBox("Include Drums")
        self.include_drums.setChecked(True)
        self.include_drums.setToolTip("Generate drum track that follows the guitar rhythm")
        gen_layout.addWidget(self.include_drums, 1, 0, 1, 2)

        self.auto_export = QCheckBox("Auto-export MIDI")
        self.auto_export.setChecked(False)
        self.auto_export.setToolTip("Automatically save each generated riff as a MIDI file")
        gen_layout.addWidget(self.auto_export, 2, 0, 1, 2)

        layout.addWidget(gen_group)

        # Style Pack controls
        style_group = QGroupBox("Style Pack")
        style_group.setToolTip(
            "Style pack uses patterns from your guitar library to guide generation.\n"
            "Influences note intervals, rhythm density, and articulation."
        )
        style_layout = QVBoxLayout(style_group)

        # Status label
        self.style_pack_status = QLabel("No patterns loaded")
        self.style_pack_status.setToolTip("Number of patterns used to build the style pack")
        style_layout.addWidget(self.style_pack_status)

        # Enable checkbox
        self.use_style_pack = QCheckBox("Use Style Pack")
        self.use_style_pack.setChecked(True)
        self.use_style_pack.setToolTip("Enable style pack influence on generation")
        style_layout.addWidget(self.use_style_pack)

        # Blend slider
        blend_layout = QHBoxLayout()
        blend_layout.addWidget(QLabel("Influence:"))
        self.style_blend_slider = QSlider(Qt.Orientation.Horizontal)
        self.style_blend_slider.setRange(0, 100)
        self.style_blend_slider.setValue(40)
        self.style_blend_slider.setToolTip("How much the style pack influences generation (0-100%)")
        blend_layout.addWidget(self.style_blend_slider)
        self.style_blend_label = QLabel("40%")
        self.style_blend_label.setMinimumWidth(35)
        blend_layout.addWidget(self.style_blend_label)
        style_layout.addLayout(blend_layout)

        # Connect slider to label update
        self.style_blend_slider.valueChanged.connect(
            lambda v: self.style_blend_label.setText(f"{v}%")
        )

        # Rebuild button
        self.btn_rebuild_style = QPushButton("Rebuild from Library")
        self.btn_rebuild_style.setToolTip("Rebuild style pack from current guitar pattern library")
        self.btn_rebuild_style.clicked.connect(self._rebuild_style_pack)
        style_layout.addWidget(self.btn_rebuild_style)

        layout.addWidget(style_group)

        # Update status display
        self._update_style_pack_status()

        # Spacer
        layout.addStretch()

        # Progress bar
        self.progress = QProgressBar()
        self.progress.setVisible(False)
        layout.addWidget(self.progress)

        # Generate button
        self.btn_generate = QPushButton("Generate")
        self.btn_generate.setObjectName("generateButton")
        self.btn_generate.setMinimumHeight(50)
        self.btn_generate.setToolTip("Generate riffs using current settings (creates 'Count' variations)")
        self.btn_generate.clicked.connect(self._on_generate)
        layout.addWidget(self.btn_generate)

        return panel

    def _create_results_panel(self) -> QWidget:
        """Create the right results panel."""
        panel = QFrame()
        panel.setFrameShape(QFrame.Shape.StyledPanel)
        layout = QVBoxLayout(panel)

        # Transport controls at top
        self.transport = TransportWidget()
        self.transport.tempo_changed.connect(self._on_transport_tempo_changed)
        layout.addWidget(self.transport)

        # Tab viewer (scrolling tablature with playhead)
        self.tab_viewer = TabViewerWidget()
        layout.addWidget(self.tab_viewer)

        # Header
        header = QHBoxLayout()
        title = QLabel("Generated Takes")
        title.setObjectName("sectionLabel")
        header.addWidget(title)

        header.addStretch()

        self.btn_clear = QPushButton("Clear All")
        self.btn_clear.setToolTip("Remove all generated takes from the list")
        self.btn_clear.clicked.connect(self._clear_takes)
        header.addWidget(self.btn_clear)

        self.btn_export_all = QPushButton("Export All")
        self.btn_export_all.setToolTip("Export all generated takes as MIDI files to a folder")
        self.btn_export_all.clicked.connect(self._export_all)
        header.addWidget(self.btn_export_all)

        layout.addLayout(header)

        # Takes list
        self.takes_list = QListWidget()
        self.takes_list.setSpacing(4)
        self.takes_list.setToolTip("Select a take to preview in tab viewer. Double-click to export.")
        self.takes_list.itemDoubleClicked.connect(self._on_take_double_click)
        layout.addWidget(self.takes_list)

        # Take actions
        actions = QHBoxLayout()

        self.btn_play = QPushButton("Play")
        self.btn_play.setEnabled(False)
        self.btn_play.setToolTip("Play selected take via MIDI")
        self.btn_play.clicked.connect(self._play_selected)
        actions.addWidget(self.btn_play)

        self.btn_stop = QPushButton("Stop")
        self.btn_stop.setEnabled(False)
        self.btn_stop.setToolTip("Stop MIDI playback")
        self.btn_stop.clicked.connect(self._stop_playback)
        actions.addWidget(self.btn_stop)

        self.btn_export = QPushButton("Export MIDI")
        self.btn_export.setEnabled(False)
        self.btn_export.setToolTip("Save selected take as a MIDI file")
        self.btn_export.clicked.connect(self._export_selected)
        actions.addWidget(self.btn_export)

        self.btn_export_tab = QPushButton("Export Tab")
        self.btn_export_tab.setEnabled(False)
        self.btn_export_tab.setToolTip("Save selected take as ASCII tablature text file")
        self.btn_export_tab.clicked.connect(self._export_selected_tab)
        actions.addWidget(self.btn_export_tab)

        layout.addLayout(actions)

        return panel

    def _populate_presets(self):
        """Populate preset combo box."""
        self.preset_combo.clear()
        for preset in Preset.builtin_presets():
            self.preset_combo.addItem(preset.name, preset.preset_id)

    def _load_settings(self):
        """Load settings from config."""
        settings = get_gui_settings()
        self.tempo_spin.setValue(settings.last_bpm)
        self.bars_spin.setValue(settings.last_bars)

        # Find and set tuning
        idx = self.tuning_combo.findText(settings.last_tuning)
        if idx >= 0:
            self.tuning_combo.setCurrentIndex(idx)

        # Find and set time signature
        time_sig = getattr(settings, 'last_time_sig', '4/4')
        idx = self.time_sig_combo.findText(time_sig)
        if idx >= 0:
            self.time_sig_combo.setCurrentIndex(idx)

        # Find and set role
        idx = self.role_combo.findText(settings.last_role)
        if idx >= 0:
            self.role_combo.setCurrentIndex(idx)

    def _save_settings(self):
        """Save settings to config."""
        settings = get_gui_settings()
        settings.last_bpm = self.tempo_spin.value()
        settings.last_bars = self.bars_spin.value()
        settings.last_tuning = self.tuning_combo.currentText()
        settings.last_time_sig = self.time_sig_combo.currentText()
        settings.last_role = self.role_combo.currentText()
        get_config_manager().save_gui_settings()

    def _connect_signals(self):
        """Connect internal signals."""
        self.tempo_spin.valueChanged.connect(lambda v: self.bpm_changed.emit(v))
        self.takes_list.currentRowChanged.connect(self._on_take_selected)

    def _randomize_seed(self):
        """Generate a new random seed."""
        self._current_seed = random_seed()
        self.seed_edit.setText(str(self._current_seed))
        self.seed_changed.emit(self._current_seed)

    def _get_seed(self) -> int:
        """Get current seed value."""
        text = self.seed_edit.text().strip()
        if text:
            try:
                return int(text)
            except ValueError:
                pass
        # Generate new seed
        self._randomize_seed()
        return self._current_seed

    def _parse_time_sig(self, text: str) -> tuple[int, int]:
        """Parse time signature string like '4/4' to tuple (4, 4)."""
        try:
            parts = text.split("/")
            return (int(parts[0]), int(parts[1]))
        except (ValueError, IndexError):
            return (4, 4)

    def _on_generate(self):
        """Generate riffs."""
        self._save_settings()

        count = self.count_spin.value()
        base_seed = self._get_seed()
        bpm = self.tempo_spin.value()
        bars = self.bars_spin.value()
        role = self.role_combo.currentText()
        time_sig = self._parse_time_sig(self.time_sig_combo.currentText())
        tuning_name = self.tuning_combo.currentText()
        tuning = TUNING_PRESETS.get(tuning_name, TUNING_PRESETS["Drop C"])
        include_drums = self.include_drums.isChecked()
        auto_export = self.auto_export.isChecked()

        # Get selected preset for drum configuration
        preset_id = self.preset_combo.currentData()
        preset = None
        for p in Preset.builtin_presets():
            if p.preset_id == preset_id:
                preset = p
                break

        # Configure drum generator from preset
        if preset:
            drum_config = DrumConfig.from_preset(preset)
            self._drum_gen.set_config(drum_config)

        self.progress.setVisible(True)
        self.progress.setMaximum(count)
        self.progress.setValue(0)
        self.btn_generate.setEnabled(False)

        info(f"Generating {count} riffs: bpm={bpm}, bars={bars}, time_sig={time_sig[0]}/{time_sig[1]}, role={role}, preset={preset_id}")

        # Process generation in batches using timer to keep UI responsive
        self._gen_queue = {
            "remaining": count,
            "base_seed": base_seed,
            "bpm": bpm,
            "bars": bars,
            "time_sig": time_sig,
            "role": role,
            "tuning": tuning,
            "tuning_name": tuning_name,
            "include_drums": include_drums,
            "auto_export": auto_export,
            "current": 0,
            "preset": preset,
        }

        QTimer.singleShot(10, self._generate_next)

    def _generate_next(self):
        """Generate next riff in queue."""
        q = self._gen_queue
        if q["remaining"] <= 0:
            self._finish_generation()
            return

        idx = q["current"]
        seed = q["base_seed"] + idx

        with LoggedOperation(f"Generate riff {idx+1}", "Generator"):
            rng = Random(seed)

            # Include preset_id so generators can use preset parameters
            preset = q.get("preset")
            preset_id = preset.preset_id if preset else None

            params = SongParams(
                seed=seed,
                bpm=q["bpm"],
                tuning=q["tuning"],
                time_sig=q["time_sig"],
                preset_id=preset_id,
            )
            slot = Slot(role=q["role"], min_bars=q["bars"], max_bars=q["bars"])

            # Get active style pack (respects checkbox) and set blend
            style_pack = self._get_active_style_pack()
            if style_pack:
                style_pack.blend = self._get_style_blend()

            result = self._registry.generate(params, slot, style_pack, rng)

            if result:
                section = result.section

                if q["include_drums"]:
                    self._drum_gen.add_to_section(section, rng)

                # Add to takes list
                self._add_take(seed, section, q["bpm"], q["tuning_name"])

                log_generation(
                    seed=seed,
                    generator=result.trace.get("generator", "unknown"),
                    params={"bpm": q["bpm"], "bars": q["bars"], "role": q["role"]},
                    result_bars=section.bars,
                    result_events=len(section.events),
                )

                # Auto-export if enabled
                if q["auto_export"]:
                    self._export_take(seed, section, q["bpm"], q["tuning"])

        q["remaining"] -= 1
        q["current"] += 1
        self.progress.setValue(q["current"])

        # Continue with next
        QTimer.singleShot(1, self._generate_next)

    def _finish_generation(self):
        """Clean up after generation."""
        self.progress.setVisible(False)
        self.btn_generate.setEnabled(True)
        self.status_message.emit(f"Generated {self._gen_queue['current']} riffs")
        debug(f"Generation complete: {self._gen_queue['current']} riffs")

    def _add_take(self, seed: int, section, bpm: int, tuning_name: str):
        """Add a take to the list."""
        self._generated_takes.append({
            "seed": seed,
            "section": section,
            "bpm": bpm,
            "tuning_name": tuning_name,
        })

        # Create list item
        item = QListWidgetItem()
        item.setText(
            f"Take {len(self._generated_takes)}: "
            f"Seed {seed} | {section.bars} bars | {section.role.value}"
        )
        item.setData(Qt.ItemDataRole.UserRole, len(self._generated_takes) - 1)
        self.takes_list.addItem(item)

    def _on_take_selected(self, row: int):
        """Handle take selection."""
        has_selection = row >= 0
        self.btn_play.setEnabled(has_selection)
        self.btn_stop.setEnabled(has_selection)
        self.btn_export.setEnabled(has_selection)
        self.btn_export_tab.setEnabled(has_selection)

        # Update tab viewer AND player with selected take
        # This ensures they stay in sync
        if has_selection:
            take = self._get_selected_take()
            if take:
                tuning = TUNING_PRESETS.get(take["tuning_name"], TUNING_PRESETS["Drop C"])
                self.tab_viewer.set_section(take["section"], tuning)

                # Also load into player so tab and playback stay in sync
                player = self.transport.get_player()
                player.load_section(take["section"], take["bpm"])
                self.transport.set_tempo(take["bpm"])
        else:
            self.tab_viewer.clear()

    def _on_transport_tempo_changed(self, bpm: int):
        """Handle tempo change from transport."""
        self.tempo_spin.setValue(bpm)
        self.bpm_changed.emit(bpm)

    def _on_take_double_click(self, item: QListWidgetItem):
        """Handle double-click on take."""
        self._export_selected()

    def _get_selected_take(self):
        """Get currently selected take data."""
        row = self.takes_list.currentRow()
        if row < 0 or row >= len(self._generated_takes):
            return None
        return self._generated_takes[row]

    def _play_selected(self):
        """Play selected take via MIDI."""
        take = self._get_selected_take()
        if not take:
            return

        player = self.transport.get_player()

        # Load section into player
        player.load_section(take["section"], take["bpm"])

        # Sync transport tempo
        self.transport.set_tempo(take["bpm"])

        # Start playback
        player.play()

        self.status_message.emit(f"Playing take (seed: {take['seed']})...")
        info(f"Playing take: seed={take['seed']}, bpm={take['bpm']}")

    def _stop_playback(self):
        """Stop current playback."""
        player = self.transport.get_player()
        player.stop()
        self.status_message.emit("Playback stopped")

    def _export_selected(self):
        """Export selected take to MIDI."""
        take = self._get_selected_take()
        if not take:
            return

        # Get output path
        default_name = f"riff_{take['seed']}.mid"
        default_dir = str(get_exports_dir())

        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export MIDI",
            f"{default_dir}/{default_name}",
            "MIDI Files (*.mid)"
        )

        if path:
            tuning = TUNING_PRESETS.get(take["tuning_name"], TUNING_PRESETS["Drop C"])
            self._export_take(take["seed"], take["section"], take["bpm"], tuning, path)
            self.status_message.emit(f"Exported: {path}")
            get_config_manager().add_recent_export(path)

    def _export_selected_tab(self):
        """Export selected take to ASCII tab."""
        take = self._get_selected_take()
        if not take:
            return

        default_name = f"riff_{take['seed']}.txt"
        default_dir = str(get_exports_dir())

        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Tab",
            f"{default_dir}/{default_name}",
            "Text Files (*.txt)"
        )

        if path:
            tuning = TUNING_PRESETS.get(take["tuning_name"], TUNING_PRESETS["Drop C"])
            exporter = TabExporter()
            exporter.export_section(take["section"], tuning, out_path=path)
            self.status_message.emit(f"Exported tab: {path}")

    def _export_take(self, seed: int, section, bpm: int, tuning, path: str = None):
        """Export a take to MIDI."""
        if path is None:
            path = get_exports_dir() / f"riff_{seed}.mid"

        export_section_to_midi(section, bpm, path)
        info(f"Exported MIDI: {path}")

    def _export_all(self):
        """Export all takes."""
        if not self._generated_takes:
            return

        # Get output directory
        dir_path = QFileDialog.getExistingDirectory(
            self,
            "Select Output Directory",
            str(get_exports_dir())
        )

        if dir_path:
            for take in self._generated_takes:
                tuning = TUNING_PRESETS.get(take["tuning_name"], TUNING_PRESETS["Drop C"])
                path = Path(dir_path) / f"riff_{take['seed']}.mid"
                self._export_take(take["seed"], take["section"], take["bpm"], tuning, str(path))

            self.status_message.emit(f"Exported {len(self._generated_takes)} takes to {dir_path}")

    def _clear_takes(self):
        """Clear all generated takes."""
        self._generated_takes.clear()
        self.takes_list.clear()
        self.btn_play.setEnabled(False)
        self.btn_export.setEnabled(False)
        self.btn_export_tab.setEnabled(False)
        self.status_message.emit("Cleared all takes")

    def new_session(self):
        """Start a new generation session."""
        self._clear_takes()
        self._randomize_seed()

    def export_current(self):
        """Export current selection or all."""
        if self.takes_list.currentRow() >= 0:
            self._export_selected()
        elif self._generated_takes:
            self._export_all()

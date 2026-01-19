"""Transport controls widget for playback control."""

from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QPushButton, QLabel, QSlider,
    QSpinBox, QCheckBox, QComboBox, QFrame
)
from PySide6.QtCore import Qt, Signal, QTimer

from rifffoundry.playback import MidiPlayer, PlayerState, get_player
from rifffoundry.utils.debug_logger import info, debug


class TransportWidget(QWidget):
    """Transport controls for MIDI playback.

    Provides play/pause/stop controls, tempo, loop toggle,
    and position display.
    """

    # Signals
    play_clicked = Signal()
    stop_clicked = Signal()
    tempo_changed = Signal(int)
    loop_changed = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)

        self._player = get_player()
        self._last_player_state = PlayerState.STOPPED
        self._setup_ui()

        # Position update timer - polls player state
        self._position_timer = QTimer(self)
        self._position_timer.timeout.connect(self._update_position)
        self._position_timer.setInterval(100)
        self._position_timer.start()  # Always running, polls player state

    def _setup_ui(self):
        """Setup transport UI."""
        layout = QHBoxLayout(self)
        layout.setContentsMargins(5, 5, 5, 5)
        layout.setSpacing(10)

        # Play/Pause button
        self.btn_play = QPushButton()
        self.btn_play.setFixedSize(40, 40)
        self.btn_play.setText("\u25B6")  # Play triangle
        self.btn_play.setToolTip("Play (Space)")
        self.btn_play.clicked.connect(self._on_play_clicked)
        layout.addWidget(self.btn_play)

        # Stop button
        self.btn_stop = QPushButton()
        self.btn_stop.setFixedSize(40, 40)
        self.btn_stop.setText("\u25A0")  # Stop square
        self.btn_stop.setToolTip("Stop")
        self.btn_stop.clicked.connect(self._on_stop_clicked)
        layout.addWidget(self.btn_stop)

        # Separator
        sep1 = QFrame()
        sep1.setFrameShape(QFrame.Shape.VLine)
        layout.addWidget(sep1)

        # Position display
        self.lbl_position = QLabel("0:00.0")
        self.lbl_position.setFixedWidth(60)
        self.lbl_position.setToolTip("Position")
        layout.addWidget(self.lbl_position)

        # Bar/beat display
        self.lbl_bar_beat = QLabel("1.1")
        self.lbl_bar_beat.setFixedWidth(40)
        self.lbl_bar_beat.setToolTip("Bar.Beat")
        layout.addWidget(self.lbl_bar_beat)

        # Separator
        sep2 = QFrame()
        sep2.setFrameShape(QFrame.Shape.VLine)
        layout.addWidget(sep2)

        # Tempo
        layout.addWidget(QLabel("BPM:"))
        self.tempo_spin = QSpinBox()
        self.tempo_spin.setRange(30, 400)
        self.tempo_spin.setValue(140)
        self.tempo_spin.setFixedWidth(60)
        self.tempo_spin.valueChanged.connect(self._on_tempo_changed)
        layout.addWidget(self.tempo_spin)

        # Loop toggle
        self.chk_loop = QCheckBox("Loop")
        self.chk_loop.setChecked(False)
        self.chk_loop.toggled.connect(self._on_loop_changed)
        layout.addWidget(self.chk_loop)

        # Separator
        sep3 = QFrame()
        sep3.setFrameShape(QFrame.Shape.VLine)
        layout.addWidget(sep3)

        # MIDI output selector
        layout.addWidget(QLabel("MIDI:"))
        self.midi_combo = QComboBox()
        self.midi_combo.setFixedWidth(150)
        self.midi_combo.setToolTip("MIDI Output Port")
        self._refresh_midi_ports()
        self.midi_combo.currentIndexChanged.connect(self._on_midi_port_changed)
        layout.addWidget(self.midi_combo)

        # Refresh ports button
        self.btn_refresh = QPushButton("\u21BB")  # Refresh symbol
        self.btn_refresh.setFixedSize(30, 30)
        self.btn_refresh.setToolTip("Refresh MIDI ports")
        self.btn_refresh.clicked.connect(self._refresh_midi_ports)
        layout.addWidget(self.btn_refresh)

        layout.addStretch()

    def _refresh_midi_ports(self):
        """Refresh available MIDI ports."""
        self.midi_combo.clear()
        self.midi_combo.addItem("(Virtual Port)", -1)

        ports = self._player.list_ports()
        for i, port in enumerate(ports):
            self.midi_combo.addItem(port, i)

    def _on_play_clicked(self):
        """Handle play/pause button click."""
        if self._player.state == PlayerState.PLAYING:
            self._player.pause()
        else:
            self._player.play()
        self.play_clicked.emit()

    def _on_stop_clicked(self):
        """Handle stop button click."""
        self._player.stop()
        self.stop_clicked.emit()

    def _on_tempo_changed(self, value: int):
        """Handle tempo change."""
        self._player.bpm = value
        self.tempo_changed.emit(value)

    def _on_loop_changed(self, checked: bool):
        """Handle loop toggle."""
        self._player.loop = checked
        self.loop_changed.emit(checked)

    def _on_midi_port_changed(self, index: int):
        """Handle MIDI port selection."""
        port_index = self.midi_combo.currentData()
        if port_index is not None and port_index >= 0:
            self._player.set_port(port_index)
            info(f"MIDI port changed to: {self.midi_combo.currentText()}")

    def _update_position(self):
        """Update position display from player (called by timer)."""
        current_state = self._player.state

        # Handle state transitions
        if current_state != self._last_player_state:
            if current_state == PlayerState.PLAYING:
                self.btn_play.setText("\u23F8")  # Pause symbol
                self.btn_play.setToolTip("Pause (Space)")
            else:
                self.btn_play.setText("\u25B6")  # Play symbol
                self.btn_play.setToolTip("Play (Space)")
                if current_state == PlayerState.STOPPED:
                    self.lbl_position.setText("0:00.0")
                    self.lbl_bar_beat.setText("1.1")
            self._last_player_state = current_state

        # Update position display when playing
        if current_state == PlayerState.PLAYING:
            pos_ms = self._player._position_ms
            minutes = int(pos_ms // 60000)
            seconds = (pos_ms % 60000) / 1000
            self.lbl_position.setText(f"{minutes}:{seconds:04.1f}")

            # Update bar.beat display
            bpm = self._player.bpm
            beat_duration_ms = 60000.0 / bpm
            current_beat = int(pos_ms / beat_duration_ms)
            bar = current_beat // 4 + 1
            beat_in_bar = current_beat % 4 + 1
            self.lbl_bar_beat.setText(f"{bar}.{beat_in_bar}")

    def set_tempo(self, bpm: int):
        """Set tempo from external source.

        Args:
            bpm: Tempo in BPM
        """
        self.tempo_spin.blockSignals(True)
        self.tempo_spin.setValue(bpm)
        self.tempo_spin.blockSignals(False)
        self._player.bpm = bpm

    def get_player(self) -> MidiPlayer:
        """Get the MIDI player instance.

        Returns:
            MidiPlayer instance
        """
        return self._player

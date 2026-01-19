"""Metronome/click track for playback sync."""

import time
import threading
from dataclasses import dataclass
from typing import Callable

from rifffoundry.utils.debug_logger import debug


@dataclass
class MetronomeConfig:
    """Metronome configuration."""
    bpm: int = 140
    beats_per_bar: int = 4
    enabled: bool = True
    accent_downbeat: bool = True
    click_note: int = 76  # High wood block (GM)
    accent_note: int = 77  # Low wood block
    channel: int = 9  # Drum channel
    velocity: int = 100
    accent_velocity: int = 120


class Metronome:
    """Click track generator.

    Produces regular clicks at the specified tempo.
    Can output via MIDI or callback.
    """

    def __init__(self, config: MetronomeConfig | None = None):
        """Initialize metronome.

        Args:
            config: Metronome configuration
        """
        self.config = config or MetronomeConfig()
        self._running = False
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()

        # Callbacks
        self._on_click: Callable[[int, int, bool], None] | None = None
        self._midi_out = None

    def set_midi_output(self, midi_out) -> None:
        """Set MIDI output for clicks.

        Args:
            midi_out: rtmidi.MidiOut instance
        """
        self._midi_out = midi_out

    def set_callback(self, callback: Callable[[int, int, bool], None]) -> None:
        """Set click callback.

        Args:
            callback: Called with (bar, beat, is_downbeat)
        """
        self._on_click = callback

    def start(self) -> None:
        """Start metronome."""
        if self._running:
            return

        self._stop_event.clear()
        self._running = True

        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        debug("Metronome started")

    def stop(self) -> None:
        """Stop metronome."""
        if not self._running:
            return

        self._running = False
        self._stop_event.set()

        if self._thread:
            self._thread.join(timeout=0.5)
            self._thread = None

        debug("Metronome stopped")

    def _run(self) -> None:
        """Metronome loop."""
        beat_duration = 60.0 / self.config.bpm
        bar = 1
        beat = 1

        next_beat_time = time.time()

        while not self._stop_event.is_set():
            current_time = time.time()

            if current_time >= next_beat_time:
                is_downbeat = (beat == 1)
                self._click(bar, beat, is_downbeat)

                # Advance
                beat += 1
                if beat > self.config.beats_per_bar:
                    beat = 1
                    bar += 1

                next_beat_time += beat_duration

            # Sleep until next beat
            sleep_time = next_beat_time - time.time()
            if sleep_time > 0:
                time.sleep(min(sleep_time, 0.01))

    def _click(self, bar: int, beat: int, is_downbeat: bool) -> None:
        """Produce a click."""
        if not self.config.enabled:
            return

        # Callback
        if self._on_click:
            try:
                self._on_click(bar, beat, is_downbeat)
            except Exception:
                pass

        # MIDI output
        if self._midi_out:
            note = (
                self.config.accent_note if is_downbeat and self.config.accent_downbeat
                else self.config.click_note
            )
            velocity = (
                self.config.accent_velocity if is_downbeat and self.config.accent_downbeat
                else self.config.velocity
            )

            try:
                # Note on
                self._midi_out.send_message([
                    0x90 | self.config.channel,
                    note,
                    velocity
                ])
                # Note off after short duration
                time.sleep(0.05)
                self._midi_out.send_message([
                    0x80 | self.config.channel,
                    note,
                    0
                ])
            except Exception:
                pass

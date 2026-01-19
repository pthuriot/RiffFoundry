"""MIDI playback using python-rtmidi.

Provides real-time MIDI playback for preview and live listening.
"""

import time
import threading
from dataclasses import dataclass
from enum import Enum, auto
from typing import Callable

from rifffoundry.core.models import Section, Song, Event, EventType
from rifffoundry.utils.debug_logger import info, debug, warning


class PlayerState(Enum):
    """Playback state."""
    STOPPED = auto()
    PLAYING = auto()
    PAUSED = auto()


@dataclass
class PlaybackEvent:
    """Scheduled playback event."""
    time_ms: float  # Absolute time in milliseconds
    midi_note: int
    velocity: int
    channel: int
    is_note_on: bool


class MidiPlayer:
    """Real-time MIDI player using rtmidi.

    Features:
    - Play sections and songs
    - Looping support
    - Transport controls (play, pause, stop)
    - Virtual MIDI port or connect to existing
    """

    # General MIDI program numbers (0-indexed)
    # See: https://en.wikipedia.org/wiki/General_MIDI#Program_change_events
    GM_DISTORTION_GUITAR = 30  # Distortion Guitar
    GM_OVERDRIVEN_GUITAR = 29  # Overdriven Guitar
    GM_ELECTRIC_BASS_FINGER = 33  # Electric Bass (finger)
    GM_ELECTRIC_BASS_PICK = 34  # Electric Bass (pick)
    GM_SLAP_BASS = 36  # Slap Bass 1

    # Channel assignments
    CHANNEL_GUITAR_L = 0
    CHANNEL_GUITAR_R = 1
    CHANNEL_BASS = 2
    CHANNEL_DRUMS = 9  # Standard GM drum channel

    def __init__(self, port_name: str = "RiffFoundry"):
        """Initialize MIDI player.

        Args:
            port_name: Name for virtual MIDI port
        """
        self._port_name = port_name
        self._midi_out = None
        self._state = PlayerState.STOPPED
        self._playback_thread: threading.Thread | None = None
        self._stop_event = threading.Event()

        # Playback settings
        self._bpm = 140
        self._loop = False
        self._loop_start_bar = 1
        self._loop_end_bar: int | None = None

        # Instrument settings
        self._guitar_program = self.GM_DISTORTION_GUITAR
        self._bass_program = self.GM_ELECTRIC_BASS_PICK

        # Callbacks
        self._on_position_change: Callable[[int, int], None] | None = None
        self._on_state_change: Callable[[PlayerState], None] | None = None
        self._on_note: Callable[[int, int, bool], None] | None = None  # (note, channel, is_on)

        # Current playback data
        self._events: list[PlaybackEvent] = []
        self._position_ms: float = 0.0

        # Timing metadata for seek and position tracking
        self._steps_per_bar: int = 16
        self._steps_per_beat: int = 4
        self._step_duration_ms: float = 0.0
        self._total_bars: int = 0

        # Section boundaries for song playback: [(start_bar, end_bar, section_id), ...]
        self._section_boundaries: list[tuple[int, int, str]] = []

        # Last reported position (to avoid callback spam)
        self._last_reported_bar: int = 0
        self._last_reported_step: int = -1

    def _ensure_output(self) -> bool:
        """Ensure MIDI output is available.

        Returns:
            True if output is ready
        """
        if self._midi_out is not None:
            return True

        try:
            import rtmidi
        except ImportError:
            warning("python-rtmidi not installed. MIDI playback disabled.")
            return False

        try:
            self._midi_out = rtmidi.MidiOut()

            # Try to open virtual port (not supported on all platforms)
            try:
                self._midi_out.open_virtual_port(self._port_name)
                info(f"Opened virtual MIDI port: {self._port_name}")
                return True
            except (rtmidi.SystemError, NotImplementedError):
                # Fall back to first available port
                ports = self._midi_out.get_ports()
                if ports:
                    self._midi_out.open_port(0)
                    info(f"Opened MIDI port: {ports[0]}")
                    return True
                else:
                    warning("No MIDI output ports available")
                    return False

        except Exception as e:
            warning(f"Failed to initialize MIDI output: {e}")
            self._midi_out = None
            return False

    def list_ports(self) -> list[str]:
        """List available MIDI output ports.

        Returns:
            List of port names
        """
        try:
            import rtmidi
            midi_out = rtmidi.MidiOut()
            return midi_out.get_ports()
        except ImportError:
            return []

    def set_port(self, port_index: int) -> bool:
        """Connect to a specific MIDI port.

        Args:
            port_index: Index of port to use

        Returns:
            True if successful
        """
        try:
            import rtmidi
            if self._midi_out:
                self._midi_out.close_port()
            self._midi_out = rtmidi.MidiOut()
            self._midi_out.open_port(port_index)
            return True
        except Exception as e:
            warning(f"Failed to set MIDI port: {e}")
            return False

    @property
    def state(self) -> PlayerState:
        """Current playback state."""
        return self._state

    @property
    def bpm(self) -> int:
        """Current BPM."""
        return self._bpm

    @bpm.setter
    def bpm(self, value: int):
        """Set BPM."""
        self._bpm = max(30, min(400, value))

    @property
    def loop(self) -> bool:
        """Whether looping is enabled."""
        return self._loop

    @loop.setter
    def loop(self, value: bool):
        """Enable/disable looping."""
        self._loop = value

    def set_callbacks(
        self,
        on_position: Callable[[int, int], None] | None = None,
        on_state: Callable[[PlayerState], None] | None = None,
        on_note: Callable[[int, int, bool], None] | None = None,
    ) -> None:
        """Set playback callbacks.

        Args:
            on_position: Called with (bar, step) on position change
            on_state: Called with new state on state change
            on_note: Called with (midi_note, channel, is_note_on) when notes play
        """
        self._on_position_change = on_position
        self._on_state_change = on_state
        self._on_note = on_note

    def load_section(self, section: Section, bpm: int = 140) -> None:
        """Load a section for playback.

        Args:
            section: Section to play
            bpm: Playback tempo
        """
        self._bpm = bpm
        self._events = self._section_to_playback_events(section, bpm)
        self._position_ms = 0.0
        self._loop_end_bar = section.bars
        self._total_bars = section.bars

        # Store timing metadata
        self._steps_per_bar = section.steps_per_bar
        self._steps_per_beat = section.steps_per_beat
        beat_duration_ms = 60000.0 / bpm
        self._step_duration_ms = beat_duration_ms / section.steps_per_beat

        # Single section = one boundary
        self._section_boundaries = [(1, section.bars, section.section_id)]

        # Reset position tracking
        self._last_reported_bar = 0
        self._last_reported_step = -1

        debug(f"Loaded section for playback: {len(self._events)} events, {section.bars} bars")

    def load_song(self, song: Song) -> None:
        """Load a song for playback.

        Args:
            song: Song to play
        """
        self._bpm = song.bpm
        self._events = []
        self._section_boundaries = []

        # Concatenate all sections
        bar_offset = 0
        for section in song.sections:
            section_events = self._section_to_playback_events(
                section, song.bpm, bar_offset
            )
            self._events.extend(section_events)

            # Track section boundaries
            start_bar = bar_offset + 1
            end_bar = bar_offset + section.bars
            self._section_boundaries.append((start_bar, end_bar, section.section_id))

            bar_offset += section.bars

        self._position_ms = 0.0
        self._loop_end_bar = bar_offset
        self._total_bars = bar_offset

        # Use first section's timing (assuming consistent time sig)
        if song.sections:
            first = song.sections[0]
            self._steps_per_bar = first.steps_per_bar
            self._steps_per_beat = first.steps_per_beat
            beat_duration_ms = 60000.0 / song.bpm
            self._step_duration_ms = beat_duration_ms / first.steps_per_beat

        # Reset position tracking
        self._last_reported_bar = 0
        self._last_reported_step = -1

        debug(f"Loaded song for playback: {len(self._events)} events, {bar_offset} bars, {len(self._section_boundaries)} sections")

    def _section_to_playback_events(
        self,
        section: Section,
        bpm: int,
        bar_offset: int = 0,
    ) -> list[PlaybackEvent]:
        """Convert section to playback events.

        Args:
            section: Section to convert
            bpm: Tempo
            bar_offset: Bar offset for song context

        Returns:
            List of scheduled PlaybackEvents
        """
        events = []

        # Calculate timing
        beat_duration_ms = 60000.0 / bpm
        step_duration_ms = beat_duration_ms / section.steps_per_beat

        for event in section.events:
            if event.event_type != EventType.NOTE:
                continue
            if event.midi_note is None:
                continue
            # Skip dead notes - they show in tab as "x" but don't produce pitched sound
            # (In a full implementation, these could trigger a noise/percussion sample)
            if "dead" in event.tags:
                continue

            # Calculate absolute time
            bar = event.bar + bar_offset
            step_absolute = (bar - 1) * section.steps_per_bar + event.step
            time_ms = step_absolute * step_duration_ms

            # Note on
            events.append(PlaybackEvent(
                time_ms=time_ms,
                midi_note=event.midi_note,
                velocity=event.velocity or 100,
                channel=event.channel,
                is_note_on=True,
            ))

            # Note off
            duration_ms = event.dur_steps * step_duration_ms
            events.append(PlaybackEvent(
                time_ms=time_ms + duration_ms,
                midi_note=event.midi_note,
                velocity=0,
                channel=event.channel,
                is_note_on=False,
            ))

        # Sort by time
        events.sort(key=lambda e: (e.time_ms, not e.is_note_on))
        return events

    def play(self) -> None:
        """Start or resume playback."""
        if not self._ensure_output():
            return

        if not self._events:
            warning("No content loaded for playback")
            return

        if self._state == PlayerState.PLAYING:
            return

        # Send program changes to set instruments
        self._send_program_changes()

        self._stop_event.clear()
        self._state = PlayerState.PLAYING
        self._notify_state_change()

        self._playback_thread = threading.Thread(
            target=self._playback_loop,
            daemon=True,
        )
        self._playback_thread.start()
        info("Playback started")

    def _send_program_changes(self) -> None:
        """Send MIDI program change messages to set instruments."""
        if self._midi_out is None:
            return

        try:
            # Guitar channels - distortion guitar
            self._midi_out.send_message([0xC0 | self.CHANNEL_GUITAR_L, self._guitar_program])
            self._midi_out.send_message([0xC0 | self.CHANNEL_GUITAR_R, self._guitar_program])

            # Bass channel - electric bass
            self._midi_out.send_message([0xC0 | self.CHANNEL_BASS, self._bass_program])

            # Note: Channel 9 (drums) doesn't need program change - it's always drums in GM

            debug(f"Set instruments: Guitar={self._guitar_program}, Bass={self._bass_program}")
        except Exception as e:
            debug(f"Failed to send program changes: {e}")

    def set_guitar_sound(self, program: int) -> None:
        """Set the guitar instrument sound.

        Args:
            program: GM program number (29=Overdriven, 30=Distortion)
        """
        self._guitar_program = program
        if self._midi_out and self._state != PlayerState.STOPPED:
            self._send_program_changes()

    def set_bass_sound(self, program: int) -> None:
        """Set the bass instrument sound.

        Args:
            program: GM program number (33=Finger, 34=Pick, 36=Slap)
        """
        self._bass_program = program
        if self._midi_out and self._state != PlayerState.STOPPED:
            self._send_program_changes()

    def pause(self) -> None:
        """Pause playback."""
        if self._state != PlayerState.PLAYING:
            return

        self._state = PlayerState.PAUSED
        self._stop_event.set()
        self._notify_state_change()
        self._all_notes_off()
        info("Playback paused")

    def stop(self) -> None:
        """Stop playback and reset position."""
        if self._state == PlayerState.STOPPED:
            return

        self._state = PlayerState.STOPPED
        self._stop_event.set()
        self._position_ms = 0.0
        self._notify_state_change()
        self._all_notes_off()

        if self._playback_thread:
            self._playback_thread.join(timeout=0.5)
            self._playback_thread = None

        info("Playback stopped")

    def seek_to_bar(self, bar: int, step: int = 0) -> None:
        """Seek to a specific bar and step position.

        Args:
            bar: Target bar (1-based)
            step: Target step within bar (0-based)
        """
        if self._step_duration_ms <= 0:
            return

        # Calculate target position in ms
        bar = max(1, min(bar, self._total_bars))
        step = max(0, min(step, self._steps_per_bar - 1))
        total_steps = (bar - 1) * self._steps_per_bar + step
        target_ms = total_steps * self._step_duration_ms

        was_playing = self._state == PlayerState.PLAYING

        # Stop current playback if playing
        if was_playing:
            self._stop_event.set()
            if self._playback_thread:
                self._playback_thread.join(timeout=0.3)
            self._all_notes_off()

        # Set new position
        self._position_ms = target_ms
        self._last_reported_bar = bar
        self._last_reported_step = step

        # Notify position change
        if self._on_position_change:
            try:
                self._on_position_change(bar, step)
            except Exception:
                pass

        # Resume playback if was playing
        if was_playing:
            self._stop_event.clear()
            self._state = PlayerState.PLAYING
            self._playback_thread = threading.Thread(
                target=self._playback_loop,
                daemon=True,
            )
            self._playback_thread.start()

        debug(f"Seeked to bar {bar}, step {step} ({target_ms:.1f}ms)")

    def seek_to_section(self, section_index: int) -> None:
        """Seek to the start of a section.

        Args:
            section_index: Index of section in song (0-based)
        """
        if section_index < 0 or section_index >= len(self._section_boundaries):
            return

        start_bar, _, _ = self._section_boundaries[section_index]
        self.seek_to_bar(start_bar, 0)

    def get_current_section_index(self) -> int:
        """Get the index of the currently playing section.

        Returns:
            Section index (0-based), or -1 if not in a section
        """
        bar, _ = self.get_position()
        for i, (start_bar, end_bar, _) in enumerate(self._section_boundaries):
            if start_bar <= bar <= end_bar:
                return i
        return -1

    def get_position(self) -> tuple[int, int]:
        """Get current playback position as bar and step.

        Returns:
            Tuple of (bar, step) where bar is 1-based and step is 0-based
        """
        if self._step_duration_ms <= 0:
            return (1, 0)

        total_steps = int(self._position_ms / self._step_duration_ms)
        bar = total_steps // self._steps_per_bar + 1
        step = total_steps % self._steps_per_bar
        return (bar, step)

    @property
    def position_ms(self) -> float:
        """Current position in milliseconds."""
        return self._position_ms

    @property
    def total_bars(self) -> int:
        """Total number of bars loaded."""
        return self._total_bars

    @property
    def section_boundaries(self) -> list[tuple[int, int, str]]:
        """Section boundaries as [(start_bar, end_bar, section_id), ...]."""
        return self._section_boundaries.copy()

    def _playback_loop(self) -> None:
        """Main playback loop (runs in thread)."""
        event_index = 0
        start_time = time.time() * 1000 - self._position_ms

        # Find starting index based on position
        while event_index < len(self._events):
            if self._events[event_index].time_ms >= self._position_ms:
                break
            event_index += 1

        # Track last position callback time to throttle updates
        last_position_callback_ms = 0
        POSITION_CALLBACK_INTERVAL_MS = 20  # ~50 Hz updates

        while not self._stop_event.is_set():
            current_time = time.time() * 1000 - start_time
            self._position_ms = current_time

            # Fire position callback (throttled)
            if current_time - last_position_callback_ms >= POSITION_CALLBACK_INTERVAL_MS:
                self._notify_position_change()
                last_position_callback_ms = current_time

            # Process due events
            while event_index < len(self._events):
                event = self._events[event_index]
                if event.time_ms > current_time:
                    break

                self._send_midi_event(event)

                # Fire note callback
                if self._on_note:
                    try:
                        self._on_note(event.midi_note, event.channel, event.is_note_on)
                    except Exception:
                        pass

                event_index += 1

            # Check for end
            if event_index >= len(self._events):
                if self._loop:
                    # Reset for loop
                    event_index = 0
                    start_time = time.time() * 1000
                    self._position_ms = 0.0
                    self._last_reported_bar = 0
                    self._last_reported_step = -1
                    self._all_notes_off()
                else:
                    break

            # Small sleep to prevent CPU spinning
            time.sleep(0.001)

        if self._state == PlayerState.PLAYING:
            self._state = PlayerState.STOPPED
            self._notify_state_change()
            self._all_notes_off()

    def _notify_position_change(self) -> None:
        """Notify position change callback if position changed."""
        if not self._on_position_change:
            return
        if self._step_duration_ms <= 0:
            return

        bar, step = self.get_position()

        # Only notify if changed
        if bar != self._last_reported_bar or step != self._last_reported_step:
            self._last_reported_bar = bar
            self._last_reported_step = step
            try:
                self._on_position_change(bar, step)
            except Exception:
                pass

    def _send_midi_event(self, event: PlaybackEvent) -> None:
        """Send a MIDI event to output."""
        if self._midi_out is None:
            return

        if event.is_note_on:
            message = [0x90 | event.channel, event.midi_note, event.velocity]
        else:
            message = [0x80 | event.channel, event.midi_note, 0]

        try:
            self._midi_out.send_message(message)
        except Exception as e:
            debug(f"MIDI send error: {e}")

    def _all_notes_off(self) -> None:
        """Send all notes off on all channels."""
        if self._midi_out is None:
            return

        for channel in range(16):
            # All Notes Off (CC 123)
            self._midi_out.send_message([0xB0 | channel, 123, 0])

    def _notify_state_change(self) -> None:
        """Notify state change callback."""
        if self._on_state_change:
            try:
                self._on_state_change(self._state)
            except Exception:
                pass

    def close(self) -> None:
        """Clean up resources."""
        self.stop()
        if self._midi_out:
            self._midi_out.close_port()
            self._midi_out = None
        info("MIDI player closed")


# Global player instance
_player: MidiPlayer | None = None


def get_player() -> MidiPlayer:
    """Get the global MIDI player instance.

    Returns:
        MidiPlayer instance
    """
    global _player
    if _player is None:
        _player = MidiPlayer()
    return _player

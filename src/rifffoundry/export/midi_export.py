"""MIDI file export using mido."""

from dataclasses import dataclass
from pathlib import Path
from typing import IO

import mido

from rifffoundry.core.models import Event, Section, Song, Track, EventType
from rifffoundry.core.grid import Grid


@dataclass
class MidiExportConfig:
    """Configuration for MIDI export.

    Attributes:
        ppq: Pulses per quarter note (ticks per beat)
        include_program_change: Include program change messages
        velocity_scale: Velocity scaling factor (0.0 to 1.0)
    """

    ppq: int = 480
    include_program_change: bool = True
    velocity_scale: float = 1.0


class MidiExporter:
    """Export sections and songs to Standard MIDI Files."""

    def __init__(self, config: MidiExportConfig | None = None):
        """Initialize exporter with config.

        Args:
            config: Export configuration
        """
        self.config = config or MidiExportConfig()

    def export_section(
        self,
        section: Section,
        bpm: int,
        out_path: str | Path | None = None,
    ) -> mido.MidiFile:
        """Export a section to MIDI.

        Args:
            section: Section to export
            bpm: Tempo in BPM
            out_path: Optional output file path

        Returns:
            MidiFile object
        """
        mid = mido.MidiFile(ticks_per_beat=self.config.ppq)
        grid = Grid(
            time_sig_num=section.time_sig[0],
            time_sig_den=section.time_sig[1],
            steps_per_beat=section.steps_per_beat,
        )

        # Track 0: Tempo and time signature
        tempo_track = mido.MidiTrack()
        mid.tracks.append(tempo_track)

        tempo_track.append(mido.MetaMessage("track_name", name="Tempo", time=0))
        tempo_track.append(
            mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(bpm), time=0)
        )
        tempo_track.append(
            mido.MetaMessage(
                "time_signature",
                numerator=section.time_sig[0],
                denominator=section.time_sig[1],
                time=0,
            )
        )
        tempo_track.append(mido.MetaMessage("end_of_track", time=0))

        # Group events by track
        track_events: dict[str, list[Event]] = {}
        for event in section.events:
            if event.track not in track_events:
                track_events[event.track] = []
            track_events[event.track].append(event)

        # Create MIDI tracks for each logical track
        for track_name, events in track_events.items():
            midi_track = self._create_track(track_name, events, grid)
            mid.tracks.append(midi_track)

        if out_path:
            mid.save(str(out_path))

        return mid

    def export_song(
        self,
        song: Song,
        out_path: str | Path | None = None,
        stems: bool = False,
    ) -> mido.MidiFile | dict[str, mido.MidiFile]:
        """Export a song to MIDI.

        Args:
            song: Song to export
            out_path: Output file path (or directory if stems=True)
            stems: Export separate files per track

        Returns:
            MidiFile or dict of track_name -> MidiFile if stems=True
        """
        if stems:
            return self._export_stems(song, out_path)

        mid = mido.MidiFile(ticks_per_beat=self.config.ppq)

        # Track 0: Tempo and markers
        tempo_track = mido.MidiTrack()
        mid.tracks.append(tempo_track)

        tempo_track.append(mido.MetaMessage("track_name", name=song.name, time=0))
        tempo_track.append(
            mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(song.bpm), time=0)
        )

        # Add section markers
        bar_offset = 0
        for section in song.sections:
            grid = Grid(
                time_sig_num=section.time_sig[0],
                time_sig_den=section.time_sig[1],
                steps_per_beat=section.steps_per_beat,
            )
            tick_pos = grid.bar_step_to_ticks(bar_offset + 1, 0, self.config.ppq)
            tempo_track.append(
                mido.MetaMessage(
                    "marker",
                    text=f"{section.role.value}: {section.section_id}",
                    time=tick_pos,
                )
            )
            bar_offset += section.bars

        tempo_track.append(mido.MetaMessage("end_of_track", time=0))

        # Collect all events across sections with absolute positions
        all_events: dict[str, list[tuple[int, Event]]] = {}
        bar_offset = 0

        for section in song.sections:
            grid = Grid(
                time_sig_num=section.time_sig[0],
                time_sig_den=section.time_sig[1],
                steps_per_beat=section.steps_per_beat,
            )

            for event in section.events:
                if event.track not in all_events:
                    all_events[event.track] = []

                # Calculate absolute tick position
                abs_bar = bar_offset + event.bar
                tick_pos = grid.bar_step_to_ticks(abs_bar, event.step, self.config.ppq)
                dur_ticks = grid.duration_steps_to_ticks(
                    event.dur_steps, self.config.ppq
                )

                all_events[event.track].append((tick_pos, event, dur_ticks))

            bar_offset += section.bars

        # Create tracks
        for track_name, events in all_events.items():
            midi_track = self._create_track_from_absolute(track_name, events)
            mid.tracks.append(midi_track)

        if out_path:
            mid.save(str(out_path))

        return mid

    def _create_track(
        self,
        track_name: str,
        events: list[Event],
        grid: Grid,
    ) -> mido.MidiTrack:
        """Create a MIDI track from events.

        Args:
            track_name: Track identifier
            events: List of events
            grid: Time grid

        Returns:
            MidiTrack with note messages
        """
        track = mido.MidiTrack()
        track.append(mido.MetaMessage("track_name", name=track_name, time=0))

        # Determine channel
        channel = self._get_channel(track_name)

        # Add program change if configured
        if self.config.include_program_change and not self._is_drum_track(track_name):
            program = self._get_program(track_name)
            track.append(mido.Message("program_change", channel=channel, program=program, time=0))

        # Build absolute-time note events
        midi_events = []
        for event in events:
            if event.event_type != EventType.NOTE or event.midi_note is None:
                continue
            # Skip dead notes - they don't produce pitched sound
            if "dead" in event.tags:
                continue

            start_tick = grid.bar_step_to_ticks(event.bar, event.step, self.config.ppq)
            dur_ticks = grid.duration_steps_to_ticks(event.dur_steps, self.config.ppq)
            velocity = int((event.velocity or 100) * self.config.velocity_scale)
            velocity = max(1, min(127, velocity))

            midi_events.append((start_tick, "on", event.midi_note, velocity))
            midi_events.append((start_tick + dur_ticks, "off", event.midi_note, 0))

        # Sort by time
        midi_events.sort(key=lambda x: (x[0], x[1] == "on"))

        # Convert to delta time
        current_tick = 0
        for tick, msg_type, note, velocity in midi_events:
            delta = tick - current_tick
            current_tick = tick

            if msg_type == "on":
                track.append(
                    mido.Message(
                        "note_on",
                        note=note,
                        velocity=velocity,
                        channel=channel,
                        time=delta,
                    )
                )
            else:
                track.append(
                    mido.Message(
                        "note_off",
                        note=note,
                        velocity=0,
                        channel=channel,
                        time=delta,
                    )
                )

        track.append(mido.MetaMessage("end_of_track", time=0))
        return track

    def _create_track_from_absolute(
        self,
        track_name: str,
        events: list[tuple[int, Event, int]],
    ) -> mido.MidiTrack:
        """Create track from events with absolute tick positions.

        Args:
            track_name: Track identifier
            events: List of (tick, event, duration_ticks)

        Returns:
            MidiTrack
        """
        track = mido.MidiTrack()
        track.append(mido.MetaMessage("track_name", name=track_name, time=0))

        channel = self._get_channel(track_name)

        if self.config.include_program_change and not self._is_drum_track(track_name):
            program = self._get_program(track_name)
            track.append(mido.Message("program_change", channel=channel, program=program, time=0))

        # Build MIDI events
        midi_events = []
        for tick, event, dur_ticks in events:
            if event.event_type != EventType.NOTE or event.midi_note is None:
                continue
            # Skip dead notes - they don't produce pitched sound
            if "dead" in event.tags:
                continue

            velocity = int((event.velocity or 100) * self.config.velocity_scale)
            velocity = max(1, min(127, velocity))

            midi_events.append((tick, "on", event.midi_note, velocity))
            midi_events.append((tick + dur_ticks, "off", event.midi_note, 0))

        midi_events.sort(key=lambda x: (x[0], x[1] == "on"))

        current_tick = 0
        for tick, msg_type, note, velocity in midi_events:
            delta = tick - current_tick
            current_tick = tick

            if msg_type == "on":
                track.append(
                    mido.Message("note_on", note=note, velocity=velocity, channel=channel, time=delta)
                )
            else:
                track.append(
                    mido.Message("note_off", note=note, velocity=0, channel=channel, time=delta)
                )

        track.append(mido.MetaMessage("end_of_track", time=0))
        return track

    def _export_stems(
        self,
        song: Song,
        out_path: str | Path | None,
    ) -> dict[str, mido.MidiFile]:
        """Export song as separate stem files.

        Args:
            song: Song to export
            out_path: Output directory

        Returns:
            Dict of track_name -> MidiFile
        """
        stems = {}
        out_dir = Path(out_path) if out_path else None

        # Collect events per track across all sections
        track_events: dict[str, list[tuple[int, Event, int]]] = {}
        bar_offset = 0

        for section in song.sections:
            grid = Grid(
                time_sig_num=section.time_sig[0],
                time_sig_den=section.time_sig[1],
                steps_per_beat=section.steps_per_beat,
            )

            for event in section.events:
                if event.track not in track_events:
                    track_events[event.track] = []

                abs_bar = bar_offset + event.bar
                tick_pos = grid.bar_step_to_ticks(abs_bar, event.step, self.config.ppq)
                dur_ticks = grid.duration_steps_to_ticks(event.dur_steps, self.config.ppq)
                track_events[event.track].append((tick_pos, event, dur_ticks))

            bar_offset += section.bars

        # Create separate MIDI file for each track
        for track_name, events in track_events.items():
            mid = mido.MidiFile(ticks_per_beat=self.config.ppq)

            # Tempo track
            tempo_track = mido.MidiTrack()
            mid.tracks.append(tempo_track)
            tempo_track.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(song.bpm), time=0))
            tempo_track.append(mido.MetaMessage("end_of_track", time=0))

            # Content track
            content_track = self._create_track_from_absolute(track_name, events)
            mid.tracks.append(content_track)

            stems[track_name] = mid

            if out_dir:
                out_dir.mkdir(parents=True, exist_ok=True)
                mid.save(str(out_dir / f"{track_name}.mid"))

        return stems

    def _get_channel(self, track_name: str) -> int:
        """Get MIDI channel for track."""
        if self._is_drum_track(track_name):
            return 9
        channel_map = {
            "gtr_od_l": 0,
            "gtr_od_r": 1,
            "gtr_clean_l": 2,
            "gtr_clean_r": 3,
            "bass": 4,
            "synth": 5,
        }
        return channel_map.get(track_name, 0)

    def _get_program(self, track_name: str) -> int:
        """Get MIDI program number for track."""
        program_map = {
            "gtr_od_l": 30,  # Distortion Guitar
            "gtr_od_r": 30,
            "gtr_clean_l": 25,  # Steel Guitar
            "gtr_clean_r": 25,
            "bass": 34,  # Electric Bass (finger)
            "synth": 81,  # Lead 2 (sawtooth)
        }
        return program_map.get(track_name, 30)

    def _is_drum_track(self, track_name: str) -> bool:
        """Check if track is a drum track."""
        return track_name in ("drums", "perc", "percussion")


def export_section_to_midi(
    section: Section,
    bpm: int,
    out_path: str | Path,
    ppq: int = 480,
) -> None:
    """Convenience function to export a section to MIDI file.

    Args:
        section: Section to export
        bpm: Tempo in BPM
        out_path: Output file path
        ppq: Pulses per quarter note
    """
    exporter = MidiExporter(MidiExportConfig(ppq=ppq))
    exporter.export_section(section, bpm, out_path)


def export_song_to_midi(
    song: Song,
    out_path: str | Path,
    ppq: int = 480,
    stems: bool = False,
) -> None:
    """Convenience function to export a song to MIDI file.

    Args:
        song: Song to export
        out_path: Output file path (or directory if stems=True)
        ppq: Pulses per quarter note
        stems: Export separate files per track
    """
    exporter = MidiExporter(MidiExportConfig(ppq=ppq))
    exporter.export_song(song, out_path, stems=stems)

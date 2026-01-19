"""MIDI file import for reference analysis.

Imports MIDI files and converts them to RiffFoundry Section format
for style pack building and reference analysis.
"""

from pathlib import Path
from typing import Generator

import mido

from rifffoundry.core.models import Event, Section, SectionRole, EventType
from rifffoundry.utils.debug_logger import info, warning


class MidiImporter:
    """Import MIDI files to Section format.

    Converts MIDI files to RiffFoundry sections for:
    - Style pack building (feature extraction)
    - Reference analysis
    - Novelty gating comparisons
    """

    # Default quantization (16th notes at 4 steps per beat)
    DEFAULT_STEPS_PER_BEAT = 4

    # Track name patterns for instrument detection
    TRACK_PATTERNS = {
        "gtr": ["guitar", "gtr", "guit", "rhythm", "lead"],
        "bass": ["bass", "bas"],
        "drums": ["drum", "drm", "kit", "perc"],
    }

    def __init__(self, steps_per_beat: int = 4):
        """Initialize importer.

        Args:
            steps_per_beat: Quantization resolution (4 = 16ths)
        """
        self.steps_per_beat = steps_per_beat

    def import_file(
        self,
        path: Path | str,
        track_filter: str | None = None,
    ) -> list[Section]:
        """Import a MIDI file.

        Args:
            path: Path to MIDI file
            track_filter: Optional track type filter ("gtr", "bass", "drums")

        Returns:
            List of imported Sections (one per track or combined)
        """
        path = Path(path)
        if not path.exists():
            warning(f"MIDI file not found: {path}")
            return []

        try:
            mid = mido.MidiFile(path)
        except Exception as e:
            warning(f"Failed to load MIDI file: {e}")
            return []

        info(f"Importing MIDI: {path} ({mid.type}, {len(mid.tracks)} tracks)")

        # Analyze timing
        ticks_per_beat = mid.ticks_per_beat
        tempo = self._extract_tempo(mid)
        bpm = int(60_000_000 / tempo) if tempo else 120

        # Process tracks
        sections = []

        for track_idx, track in enumerate(mid.tracks):
            track_name = track.name if track.name else f"Track {track_idx}"

            # Apply filter if specified
            if track_filter:
                track_type = self._detect_track_type(track_name)
                if track_type != track_filter:
                    continue

            # Extract note events
            events = self._extract_track_events(
                track=track,
                ticks_per_beat=ticks_per_beat,
                track_name=track_name,
            )

            if events:
                # Calculate section length
                max_bar = max(e.bar for e in events)

                section = Section(
                    section_id=f"import_{path.stem}_{track_idx}",
                    role=SectionRole.RIFF,
                    bars=max_bar,
                    time_sig=(4, 4),
                    steps_per_beat=self.steps_per_beat,
                    trace={
                        "source": str(path),
                        "track": track_name,
                        "bpm": bpm,
                    },
                )

                for event in events:
                    section.add_event(event)

                sections.append(section)
                info(f"  Track '{track_name}': {len(events)} events, {max_bar} bars")

        return sections

    def import_combined(
        self,
        path: Path | str,
    ) -> Section | None:
        """Import all tracks into a single combined section.

        Args:
            path: Path to MIDI file

        Returns:
            Combined Section or None
        """
        path = Path(path)
        if not path.exists():
            return None

        try:
            mid = mido.MidiFile(path)
        except Exception as e:
            warning(f"Failed to load MIDI file: {e}")
            return None

        ticks_per_beat = mid.ticks_per_beat
        tempo = self._extract_tempo(mid)
        bpm = int(60_000_000 / tempo) if tempo else 120

        all_events = []

        for track_idx, track in enumerate(mid.tracks):
            track_name = track.name if track.name else f"Track {track_idx}"
            track_type = self._detect_track_type(track_name)

            events = self._extract_track_events(
                track=track,
                ticks_per_beat=ticks_per_beat,
                track_name=track_type or "unknown",
            )
            all_events.extend(events)

        if not all_events:
            return None

        max_bar = max(e.bar for e in all_events)

        section = Section(
            section_id=f"import_{path.stem}_combined",
            role=SectionRole.RIFF,
            bars=max_bar,
            time_sig=(4, 4),
            steps_per_beat=self.steps_per_beat,
            trace={
                "source": str(path),
                "bpm": bpm,
                "combined": True,
            },
        )

        for event in all_events:
            section.add_event(event)

        info(f"Imported combined: {len(all_events)} events, {max_bar} bars")
        return section

    def _extract_tempo(self, mid: mido.MidiFile) -> int | None:
        """Extract tempo from MIDI file.

        Returns:
            Tempo in microseconds per beat, or None
        """
        for track in mid.tracks:
            for msg in track:
                if msg.type == "set_tempo":
                    return msg.tempo
        return None

    def _detect_track_type(self, track_name: str) -> str | None:
        """Detect track type from name.

        Returns:
            Track type ("gtr", "bass", "drums") or None
        """
        name_lower = track_name.lower()

        for track_type, patterns in self.TRACK_PATTERNS.items():
            for pattern in patterns:
                if pattern in name_lower:
                    return track_type

        return None

    def _extract_track_events(
        self,
        track: mido.MidiTrack,
        ticks_per_beat: int,
        track_name: str,
    ) -> list[Event]:
        """Extract note events from a track.

        Args:
            track: MIDI track
            ticks_per_beat: Ticks per beat
            track_name: Name for the track

        Returns:
            List of Events
        """
        events = []
        steps_per_bar = self.steps_per_beat * 4  # Assuming 4/4

        # Ticks per step
        ticks_per_step = ticks_per_beat // self.steps_per_beat

        # Track note-on events to pair with note-off
        active_notes: dict[int, tuple[int, int, int]] = {}  # note -> (start_tick, velocity, channel)

        absolute_tick = 0

        for msg in track:
            absolute_tick += msg.time

            if msg.type == "note_on" and msg.velocity > 0:
                # Note start
                active_notes[msg.note] = (absolute_tick, msg.velocity, msg.channel)

            elif msg.type == "note_off" or (msg.type == "note_on" and msg.velocity == 0):
                # Note end
                if msg.note in active_notes:
                    start_tick, velocity, channel = active_notes.pop(msg.note)
                    duration_ticks = absolute_tick - start_tick

                    # Convert to bar/step
                    start_step_abs = start_tick // ticks_per_step
                    duration_steps = max(1, duration_ticks // ticks_per_step)

                    bar = start_step_abs // steps_per_bar + 1
                    step = start_step_abs % steps_per_bar

                    # Determine track based on channel
                    if channel == 9:
                        event_track = "drums"
                    elif "bass" in track_name.lower():
                        event_track = "bass"
                    else:
                        event_track = "gtr_od_l"

                    # Build tags
                    tags = set()
                    if velocity >= 100:
                        tags.add("accent")
                    if duration_steps <= 1:
                        tags.add("staccato")

                    event = Event(
                        bar=bar,
                        step=step,
                        dur_steps=duration_steps,
                        track=event_track,
                        event_type=EventType.NOTE,
                        midi_note=msg.note,
                        velocity=velocity,
                        channel=channel,
                        tags=tags,
                    )
                    events.append(event)

        return events


def import_midi_file(path: Path | str) -> list[Section]:
    """Convenience function to import MIDI file.

    Args:
        path: Path to MIDI file

    Returns:
        List of imported Sections
    """
    importer = MidiImporter()
    return importer.import_file(path)


def import_midi_combined(path: Path | str) -> Section | None:
    """Convenience function to import MIDI file as combined section.

    Args:
        path: Path to MIDI file

    Returns:
        Combined Section or None
    """
    importer = MidiImporter()
    return importer.import_combined(path)

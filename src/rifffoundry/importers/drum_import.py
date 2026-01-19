"""Drum pattern MIDI import.

Imports drum MIDI files and extracts patterns for the drum pattern library.
Designed for short pattern files (1-4 bars) like loops, grooves, and fills.
"""

import uuid
from pathlib import Path

import mido

from rifffoundry.drums.patterns import (
    DrumPattern, DrumHit, DrumElement, PatternType, DrumStyle,
    MIDI_TO_ELEMENT,
)
from rifffoundry.utils.debug_logger import info, warning, debug


# Ghost note velocity threshold
GHOST_VELOCITY_THRESHOLD = 60


class DrumPatternImporter:
    """Import drum patterns from MIDI files.

    Designed for short drum pattern files:
    - 1-4 bar grooves and beats
    - Fill patterns
    - Intro/outro hits

    Extracts grid patterns, statistics, and auto-classifies style.
    """

    def __init__(self, steps_per_beat: int = 4):
        """Initialize importer.

        Args:
            steps_per_beat: Quantization resolution (4 = 16th notes)
        """
        self.steps_per_beat = steps_per_beat

    def import_file(self, path: Path | str) -> DrumPattern | None:
        """Import a single drum pattern MIDI file.

        Args:
            path: Path to MIDI file

        Returns:
            DrumPattern or None if import fails
        """
        path = Path(path)

        if not path.exists():
            warning(f"Drum MIDI file not found: {path}")
            return None

        try:
            mid = mido.MidiFile(path)
        except Exception as e:
            warning(f"Failed to load drum MIDI: {e}")
            return None

        # Extract timing info
        ticks_per_beat = mid.ticks_per_beat
        time_sig = self._extract_time_signature(mid)
        tempo_microseconds = self._extract_tempo(mid)

        # Convert microseconds per beat to BPM
        bpm = round(60_000_000 / tempo_microseconds) if tempo_microseconds > 0 else 120

        # Find drum track (channel 9 or drum-named track)
        drum_notes = self._extract_drum_notes(mid, ticks_per_beat)

        if not drum_notes:
            warning(f"No drum notes found in: {path}")
            return None

        # Calculate pattern length
        steps_per_bar = self.steps_per_beat * time_sig[0]
        max_step = max(n["step"] for n in drum_notes) if drum_notes else 0
        bars = (max_step // steps_per_bar) + 1
        total_steps = bars * steps_per_bar

        # Create pattern
        pattern_id = f"drum_{uuid.uuid4().hex[:8]}"
        name = path.stem.replace("_", " ").replace("-", " ").title()

        pattern = DrumPattern(
            pattern_id=pattern_id,
            name=name,
            steps=total_steps,
            source_file=str(path),
            bars=bars,
            time_sig=time_sig,
            bpm=bpm,
        )

        # Add hits
        for note_data in drum_notes:
            element = MIDI_TO_ELEMENT.get(note_data["midi_note"])
            if element:
                is_ghost = (
                    element == DrumElement.SNARE and
                    note_data["velocity"] < GHOST_VELOCITY_THRESHOLD
                )
                hit = DrumHit(
                    step=note_data["step"],
                    element=element,
                    velocity=note_data["velocity"],
                    is_ghost=is_ghost,
                )
                pattern.add_hit(hit)

        # Compute analysis
        pattern.compute_grids()
        pattern.compute_statistics()
        pattern.detect_style()
        pattern.detect_pattern_type()
        pattern.compute_advanced_analysis()

        info(f"Imported drum pattern: {name} ({bars} bars, {len(pattern.hits)} hits, style={pattern.detected_style.value})")

        return pattern

    def import_directory(self, path: Path | str, recursive: bool = True) -> list[DrumPattern]:
        """Import all MIDI files from a directory.

        Args:
            path: Path to directory
            recursive: Search subfolders (default True)

        Returns:
            List of imported DrumPatterns
        """
        path = Path(path)

        if not path.is_dir():
            warning(f"Not a directory: {path}")
            return []

        patterns = []

        # Use rglob for recursive search, glob for single directory
        if recursive:
            midi_files = list(path.rglob("*.mid")) + list(path.rglob("*.midi"))
        else:
            midi_files = list(path.glob("*.mid")) + list(path.glob("*.midi"))

        for midi_file in midi_files:
            pattern = self.import_file(midi_file)
            if pattern:
                patterns.append(pattern)

        info(f"Imported {len(patterns)} drum patterns from {path} (recursive={recursive})")
        return patterns

    def _extract_time_signature(self, mid: mido.MidiFile) -> tuple[int, int]:
        """Extract time signature from MIDI file."""
        for track in mid.tracks:
            for msg in track:
                if msg.type == "time_signature":
                    return (msg.numerator, msg.denominator)
        return (4, 4)  # Default

    def _extract_tempo(self, mid: mido.MidiFile) -> int:
        """Extract tempo from MIDI file (microseconds per beat)."""
        for track in mid.tracks:
            for msg in track:
                if msg.type == "set_tempo":
                    return msg.tempo
        return 500000  # Default 120 BPM

    def _extract_drum_notes(
        self,
        mid: mido.MidiFile,
        ticks_per_beat: int,
    ) -> list[dict]:
        """Extract drum notes from all tracks.

        For drum pattern files, we accept notes from ANY channel since:
        - Standard GM drums use channel 9
        - EZDrummer/Superior Drummer files use channel 0
        - Other VSTs may use different channels

        We use note number range (typically 22-81 for drums) as validation.

        Returns:
            List of {midi_note, step, velocity, duration_steps}
        """
        notes = []
        ticks_per_step = ticks_per_beat // self.steps_per_beat

        # Drum note range (extended for various drum VSTs)
        # Standard GM: 35-81, but EZD/SD use lower notes too
        DRUM_NOTE_MIN = 20
        DRUM_NOTE_MAX = 90

        for track in mid.tracks:
            # Track note-on to match with note-off
            active_notes: dict[int, tuple[int, int]] = {}  # note -> (start_tick, velocity)
            absolute_tick = 0

            for msg in track:
                absolute_tick += msg.time

                if msg.type == "note_on" and msg.velocity > 0:
                    # Accept notes in drum range from any channel
                    if DRUM_NOTE_MIN <= msg.note <= DRUM_NOTE_MAX:
                        active_notes[msg.note] = (absolute_tick, msg.velocity)

                elif msg.type == "note_off" or (msg.type == "note_on" and msg.velocity == 0):
                    if msg.note in active_notes:
                        start_tick, velocity = active_notes.pop(msg.note)
                        duration_ticks = absolute_tick - start_tick

                        # Convert to step
                        step = start_tick // ticks_per_step
                        duration_steps = max(1, duration_ticks // ticks_per_step)

                        notes.append({
                            "midi_note": msg.note,
                            "step": step,
                            "velocity": velocity,
                            "duration_steps": duration_steps,
                        })

        return notes


def import_drum_pattern(path: Path | str) -> DrumPattern | None:
    """Convenience function to import a drum pattern.

    Args:
        path: Path to MIDI file

    Returns:
        DrumPattern or None
    """
    importer = DrumPatternImporter()
    return importer.import_file(path)


def import_drum_patterns_from_directory(path: Path | str, recursive: bool = True) -> list[DrumPattern]:
    """Convenience function to import drum patterns from directory.

    Args:
        path: Path to directory
        recursive: Search subfolders (default True)

    Returns:
        List of DrumPatterns
    """
    importer = DrumPatternImporter()
    return importer.import_directory(path, recursive=recursive)

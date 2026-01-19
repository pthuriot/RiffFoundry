"""Music theory utilities: notes, scales, intervals, tunings."""

import re
from typing import Sequence

# Note names with sharps
NOTE_NAMES_SHARP = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

# Note names with flats
NOTE_NAMES_FLAT = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"]

# Mapping note names to semitone offset from C
NOTE_TO_SEMITONE = {
    "C": 0, "C#": 1, "Db": 1,
    "D": 2, "D#": 3, "Eb": 3,
    "E": 4, "Fb": 4, "E#": 5,
    "F": 5, "F#": 6, "Gb": 6,
    "G": 7, "G#": 8, "Ab": 8,
    "A": 9, "A#": 10, "Bb": 10,
    "B": 11, "Cb": 11, "B#": 0,
}

# Guitar tuning presets
TUNING_PRESETS = {
    "Drop C": ["C2", "G2", "C3", "F3", "A3", "D4"],
    "Drop A": ["A1", "E2", "A2", "D3", "F#3", "B3"],
    "Drop B": ["B1", "F#2", "B2", "E3", "G#3", "C#4"],
    "Drop D": ["D2", "A2", "D3", "G3", "B3", "E4"],
    "Standard E": ["E2", "A2", "D3", "G3", "B3", "E4"],
    "7-String Drop A": ["A1", "E2", "A2", "D3", "G3", "B3", "E4"],
    "8-String Drop E": ["E1", "B1", "E2", "A2", "D3", "G3", "B3", "E4"],
}

# Scale intervals (semitones from root)
SCALE_INTERVALS = {
    "chromatic": [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11],
    "major": [0, 2, 4, 5, 7, 9, 11],
    "minor": [0, 2, 3, 5, 7, 8, 10],
    "harmonic_minor": [0, 2, 3, 5, 7, 8, 11],
    "melodic_minor": [0, 2, 3, 5, 7, 9, 11],
    "phrygian": [0, 1, 3, 5, 7, 8, 10],
    "phrygian_dominant": [0, 1, 4, 5, 7, 8, 10],
    "locrian": [0, 1, 3, 5, 6, 8, 10],
    "lydian": [0, 2, 4, 6, 7, 9, 11],
    "mixolydian": [0, 2, 4, 5, 7, 9, 10],
    "dorian": [0, 2, 3, 5, 7, 9, 10],
    "diminished": [0, 2, 3, 5, 6, 8, 9, 11],
    "whole_tone": [0, 2, 4, 6, 8, 10],
    "pentatonic_minor": [0, 3, 5, 7, 10],
    "pentatonic_major": [0, 2, 4, 7, 9],
    "blues": [0, 3, 5, 6, 7, 10],
}

# Interval names to semitones
INTERVAL_NAMES = {
    "unison": 0, "P1": 0,
    "minor_second": 1, "m2": 1,
    "major_second": 2, "M2": 2,
    "minor_third": 3, "m3": 3,
    "major_third": 4, "M3": 4,
    "perfect_fourth": 5, "P4": 5,
    "tritone": 6, "dim5": 6, "aug4": 6,
    "perfect_fifth": 7, "P5": 7,
    "minor_sixth": 8, "m6": 8,
    "major_sixth": 9, "M6": 9,
    "minor_seventh": 10, "m7": 10,
    "major_seventh": 11, "M7": 11,
    "octave": 12, "P8": 12,
}

# GM Drum map (channel 10)
GM_DRUM_MAP = {
    "kick": 36,
    "kick_2": 35,
    "snare": 38,
    "snare_rim": 37,
    "snare_side": 40,
    "hi_hat_closed": 42,
    "hi_hat_pedal": 44,
    "hi_hat_open": 46,
    "tom_low": 45,
    "tom_mid": 47,
    "tom_high": 50,
    "tom_floor": 41,
    "crash": 49,
    "crash_2": 57,
    "ride": 51,
    "ride_bell": 53,
    "china": 52,
    "splash": 55,
}


def note_name_to_midi(note: str) -> int:
    """Convert note name (e.g., 'C4', 'Ab2') to MIDI note number.

    Args:
        note: Note name with octave (e.g., 'C4', 'F#3', 'Bb2')

    Returns:
        MIDI note number (0-127)

    Raises:
        ValueError: If note format is invalid
    """
    # Parse note name and octave
    match = re.match(r"^([A-Ga-g])([#b]?)(-?\d+)$", note)
    if not match:
        raise ValueError(f"Invalid note format: {note}")

    letter = match.group(1).upper()
    accidental = match.group(2)
    octave = int(match.group(3))

    note_name = letter + accidental
    if note_name not in NOTE_TO_SEMITONE:
        raise ValueError(f"Invalid note name: {note_name}")

    semitone = NOTE_TO_SEMITONE[note_name]
    midi = (octave + 1) * 12 + semitone

    if not 0 <= midi <= 127:
        raise ValueError(f"MIDI note {midi} out of range for {note}")

    return midi


def midi_to_note_name(midi: int, use_sharps: bool = True) -> str:
    """Convert MIDI note number to note name.

    Args:
        midi: MIDI note number (0-127)
        use_sharps: Use sharps instead of flats

    Returns:
        Note name with octave (e.g., 'C4')
    """
    if not 0 <= midi <= 127:
        raise ValueError(f"MIDI note {midi} out of range")

    octave = midi // 12 - 1
    semitone = midi % 12

    note_names = NOTE_NAMES_SHARP if use_sharps else NOTE_NAMES_FLAT
    return f"{note_names[semitone]}{octave}"


def get_scale_intervals(scale_id: str) -> list[int]:
    """Get intervals for a scale.

    Args:
        scale_id: Scale identifier (e.g., 'phrygian', 'minor')

    Returns:
        List of semitone intervals from root
    """
    return SCALE_INTERVALS.get(scale_id, SCALE_INTERVALS["chromatic"]).copy()


def get_scale_notes(root: str, scale_id: str) -> list[int]:
    """Get MIDI notes for a scale starting at root.

    Args:
        root: Root note (e.g., 'C2')
        scale_id: Scale identifier

    Returns:
        List of MIDI note numbers
    """
    root_midi = note_name_to_midi(root)
    intervals = get_scale_intervals(scale_id)
    return [root_midi + interval for interval in intervals]


def interval_to_semitones(interval: str | int) -> int:
    """Convert interval name or number to semitones.

    Args:
        interval: Interval name ('P5', 'tritone') or semitone count

    Returns:
        Number of semitones
    """
    if isinstance(interval, int):
        return interval
    return INTERVAL_NAMES.get(interval.lower(), 0)


def get_tuning_midi(tuning_name: str) -> list[int]:
    """Get MIDI note numbers for a tuning preset.

    Args:
        tuning_name: Tuning preset name (e.g., 'Drop C')

    Returns:
        List of MIDI note numbers for each string (low to high)
    """
    tuning = TUNING_PRESETS.get(tuning_name, TUNING_PRESETS["Drop C"])
    return [note_name_to_midi(n) for n in tuning]


def tuning_to_midi(tuning: Sequence[str]) -> list[int]:
    """Convert tuning note names to MIDI.

    Args:
        tuning: List of note names (e.g., ['C2', 'G2', ...])

    Returns:
        List of MIDI note numbers
    """
    return [note_name_to_midi(n) for n in tuning]


def find_fret_position(
    midi_note: int,
    tuning_midi: Sequence[int],
    max_fret: int = 24,
    prefer_low_string: bool = True,
) -> tuple[int, int] | None:
    """Find string and fret for a MIDI note.

    Args:
        midi_note: Target MIDI note
        tuning_midi: MIDI notes for each string (low to high)
        max_fret: Maximum fret number
        prefer_low_string: Prefer lower strings when multiple options

    Returns:
        Tuple of (string, fret) where string is 1-based, or None if not playable
    """
    candidates = []

    for i, open_note in enumerate(tuning_midi):
        fret = midi_note - open_note
        if 0 <= fret <= max_fret:
            candidates.append((i + 1, fret))

    if not candidates:
        return None

    if prefer_low_string:
        # Sort by string (ascending = lower strings first), then by fret
        candidates.sort(key=lambda x: (x[0], x[1]))
    else:
        # Sort by fret (prefer lower frets)
        candidates.sort(key=lambda x: (x[1], x[0]))

    return candidates[0]


def build_note_pool(
    root_midi: int,
    intervals: Sequence[int],
    octave_range: int = 1,
) -> list[int]:
    """Build a note pool from root and intervals.

    Args:
        root_midi: Root MIDI note
        intervals: Semitone intervals from root
        octave_range: Number of octaves to span

    Returns:
        List of MIDI notes in the pool
    """
    pool = []
    for octave in range(octave_range):
        for interval in intervals:
            note = root_midi + interval + (octave * 12)
            if 0 <= note <= 127:
                pool.append(note)
    return sorted(set(pool))


def transpose_note(midi_note: int, semitones: int) -> int:
    """Transpose a MIDI note.

    Args:
        midi_note: Original MIDI note
        semitones: Semitones to transpose (positive = up)

    Returns:
        Transposed MIDI note, clamped to 0-127
    """
    return max(0, min(127, midi_note + semitones))

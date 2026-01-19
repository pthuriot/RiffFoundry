"""Riff pattern importer with silence-based segmentation.

Imports MIDI and Guitar Pro files and extracts riff patterns:
- Detects guitar/bass content
- Segments by silence (1+ bar gap = new riff)
- Extracts features for each riff
- Supports single file and directory imports
- Guitar Pro (.gp, .gp5, .gpx) via PyGuitarPro
"""

from pathlib import Path
from typing import Optional
import mido

# Optional Guitar Pro support
try:
    import guitarpro
    HAS_GUITARPRO = True
except ImportError:
    HAS_GUITARPRO = False

from rifffoundry.patterns.riff_patterns import (
    RiffPattern, RiffNote, RiffPatternLibrary,
    InstrumentType, RiffStyle
)
from rifffoundry.utils.debug_logger import info, warning, debug

# Supported file extensions
MIDI_EXTENSIONS = {".mid", ".midi"}
GP_EXTENSIONS = {".gp", ".gp3", ".gp4", ".gp5", ".gpx", ".gp"}


# MIDI note ranges for instrument detection
GUITAR_RANGE = (28, 84)    # E1 to C6 (8-string extended range)
BASS_RANGE = (24, 60)      # C1 to C4 (5-string bass range)

# Standard tunings for reference
DROP_C_GUITAR = [36, 43, 48, 53, 57, 62]  # C2 G2 C3 F3 A3 D4
DROP_A_GUITAR = [33, 40, 45, 50, 54, 59]  # A1 E2 A2 D3 F#3 B3
STANDARD_BASS = [28, 33, 38, 43]  # E1 A1 D2 G2


class RiffPatternImporter:
    """Imports MIDI files and extracts riff patterns."""

    # Silence threshold: 1 bar in 16th notes
    SILENCE_THRESHOLD_STEPS = 16

    def __init__(
        self,
        steps_per_bar: int = 16,
        silence_bars: int = 1,
        velocity_threshold: int = 20,
        instrument: InstrumentType = InstrumentType.GUITAR
    ):
        """Initialize importer.

        Args:
            steps_per_bar: Grid resolution (16 = 16th notes)
            silence_bars: Number of silent bars to trigger split
            velocity_threshold: Minimum velocity to consider a hit
            instrument: Default instrument type
        """
        self.steps_per_bar = steps_per_bar
        self.silence_bars = silence_bars
        self.velocity_threshold = velocity_threshold
        self.default_instrument = instrument
        self.silence_threshold = silence_bars * steps_per_bar

    def import_file(self, path: Path | str) -> list[RiffPattern]:
        """Import a MIDI or Guitar Pro file and extract riff patterns.

        Args:
            path: Path to MIDI or GP file

        Returns:
            List of extracted RiffPattern objects (may be multiple if silence gaps)
        """
        path = Path(path)
        if not path.exists():
            warning(f"File not found: {path}")
            return []

        ext = path.suffix.lower()

        # Route to GP importer if it's a Guitar Pro file
        if ext in GP_EXTENSIONS:
            return self._import_gp_file(path)

        # Standard MIDI import
        try:
            midi = mido.MidiFile(str(path))
        except Exception as e:
            warning(f"Failed to read MIDI file {path}: {e}")
            return []

        # Extract all notes
        notes = self._extract_notes(midi)
        if not notes:
            debug(f"No notes found in {path.name}")
            return []

        # Detect instrument from pitch range
        instrument = self._detect_instrument(notes)

        # Get timing info
        ticks_per_beat = midi.ticks_per_beat
        ticks_per_step = ticks_per_beat // 4  # 16th notes

        # Extract tempo (convert microseconds per beat to BPM)
        tempo_microseconds = self._extract_tempo(midi)
        bpm = round(60_000_000 / tempo_microseconds) if tempo_microseconds > 0 else 120

        # Extract time signature
        time_sig = self._extract_time_signature(midi)

        # Segment by silence
        segments = self._segment_by_silence(notes, ticks_per_step)

        # Create patterns for each segment
        patterns = []
        for i, segment in enumerate(segments):
            pattern = self._create_pattern(
                notes=segment,
                name=f"{path.stem}_{i+1}" if len(segments) > 1 else path.stem,
                source=str(path),
                instrument=instrument,
                ticks_per_step=ticks_per_step,
                bpm=bpm,
                time_sig=time_sig,
            )
            if pattern:
                patterns.append(pattern)

        info(f"Imported {len(patterns)} riff(s) from {path.name}")
        return patterns

    def import_directory(
        self,
        path: Path | str,
        style_name: Optional[str] = None,
        recursive: bool = True
    ) -> RiffPatternLibrary:
        """Import all MIDI files from a directory as a style.

        Args:
            path: Directory path
            style_name: Name for the style/library (defaults to dir name)
            recursive: Search subfolders (default True)

        Returns:
            RiffPatternLibrary with all imported patterns
        """
        path = Path(path)
        if not path.is_dir():
            warning(f"Not a directory: {path}")
            return RiffPatternLibrary(name="Empty")

        name = style_name or path.name
        library = RiffPatternLibrary(
            name=name,
            instrument=self.default_instrument,
            source_directory=str(path)
        )

        # Find all supported files (recursive or not)
        all_files = []
        patterns_for_ext = {".mid": "*.mid", ".midi": "*.midi"}

        # Add GP patterns if supported
        if HAS_GUITARPRO:
            patterns_for_ext.update({
                ".gp": "*.gp",
                ".gp3": "*.gp3",
                ".gp4": "*.gp4",
                ".gp5": "*.gp5",
                ".gpx": "*.gpx"
            })

        for ext, pattern in patterns_for_ext.items():
            if recursive:
                all_files.extend(path.rglob(pattern))
            else:
                all_files.extend(path.glob(pattern))

        info(f"Found {len(all_files)} files to import from {path.name}")

        for music_file in all_files:
            patterns = self.import_file(music_file)
            for pattern in patterns:
                library.add_pattern(pattern)

        library.compute_statistics()
        info(f"Imported {len(library.patterns)} riffs from {path.name} (recursive={recursive})")

        return library

    def _extract_notes(self, midi: mido.MidiFile) -> list[tuple]:
        """Extract note events from MIDI file.

        Returns list of (tick, note, velocity, duration, channel) tuples.
        """
        notes = []
        current_tick = 0

        # Track active notes for duration calculation
        active_notes = {}  # (channel, note) -> start_tick

        for track in midi.tracks:
            current_tick = 0
            for msg in track:
                current_tick += msg.time

                if msg.type == "note_on" and msg.velocity > 0:
                    key = (msg.channel, msg.note)
                    active_notes[key] = current_tick

                elif msg.type == "note_off" or (msg.type == "note_on" and msg.velocity == 0):
                    key = (msg.channel, msg.note)
                    if key in active_notes:
                        start = active_notes.pop(key)
                        duration = current_tick - start
                        notes.append((
                            start,
                            msg.note,
                            100,  # Default velocity for note_off
                            duration,
                            msg.channel
                        ))

        # Handle note_on events without explicit note_off
        # (Some MIDI files use note_on with velocity 0 as note_off)

        # Sort by tick
        notes.sort(key=lambda x: x[0])
        return notes

    def _extract_tempo(self, midi: mido.MidiFile) -> int:
        """Extract tempo from MIDI file (microseconds per beat)."""
        for track in midi.tracks:
            for msg in track:
                if msg.type == "set_tempo":
                    return msg.tempo
        return 500000  # Default 120 BPM

    def _extract_time_signature(self, midi: mido.MidiFile) -> tuple[int, int]:
        """Extract time signature from MIDI file."""
        for track in midi.tracks:
            for msg in track:
                if msg.type == "time_signature":
                    return (msg.numerator, msg.denominator)
        return (4, 4)  # Default 4/4

    def _detect_instrument(self, notes: list[tuple]) -> InstrumentType:
        """Detect if notes are guitar or bass based on pitch range."""
        if not notes:
            return self.default_instrument

        pitches = [n[1] for n in notes]
        avg_pitch = sum(pitches) / len(pitches)
        min_pitch = min(pitches)
        max_pitch = max(pitches)

        # Bass typically has lower average pitch
        if avg_pitch < 45 and min_pitch < 40:
            return InstrumentType.BASS

        # Guitar range check
        if GUITAR_RANGE[0] <= min_pitch and max_pitch <= GUITAR_RANGE[1]:
            return InstrumentType.GUITAR

        # Default to guitar
        return self.default_instrument

    def _segment_by_silence(
        self,
        notes: list[tuple],
        ticks_per_step: int
    ) -> list[list[tuple]]:
        """Split notes into segments separated by silence.

        Args:
            notes: List of note tuples
            ticks_per_step: Ticks per 16th note

        Returns:
            List of note lists, one per segment
        """
        if not notes:
            return []

        silence_ticks = self.silence_threshold * ticks_per_step
        segments = []
        current_segment = []
        last_note_end = 0

        for note in notes:
            tick, pitch, vel, dur, ch = note
            note_end = tick + dur

            # Check for silence gap
            gap = tick - last_note_end
            if current_segment and gap >= silence_ticks:
                # Save current segment and start new one
                segments.append(current_segment)
                current_segment = []

            current_segment.append(note)
            last_note_end = max(last_note_end, note_end)

        # Don't forget the last segment
        if current_segment:
            segments.append(current_segment)

        return segments

    def _create_pattern(
        self,
        notes: list[tuple],
        name: str,
        source: str,
        instrument: InstrumentType,
        ticks_per_step: int,
        bpm: int = 120,
        time_sig: tuple[int, int] = (4, 4),
    ) -> Optional[RiffPattern]:
        """Create a RiffPattern from extracted notes.

        Args:
            notes: List of note tuples
            name: Pattern name
            source: Source file path
            instrument: Detected instrument type
            ticks_per_step: Ticks per 16th note
            bpm: Original tempo in BPM
            time_sig: Time signature as (numerator, denominator)

        Returns:
            RiffPattern or None if invalid
        """
        if not notes:
            return None

        # Find time range
        first_tick = notes[0][0]
        last_tick = max(n[0] + n[3] for n in notes)

        # Calculate bars (round up)
        total_ticks = last_tick - first_tick
        total_steps = (total_ticks + ticks_per_step - 1) // ticks_per_step
        bars = (total_steps + self.steps_per_bar - 1) // self.steps_per_bar
        bars = max(1, bars)

        # Create pattern
        pattern = RiffPattern(
            pattern_id="",  # Will be generated
            name=name,
            instrument=instrument,
            source_file=source,
            bars=bars,
            steps_per_bar=self.steps_per_bar,
            bpm=bpm,
            time_sig=time_sig,
        )

        # Find velocity range for accent detection
        velocities = [n[2] for n in notes if n[2] > self.velocity_threshold]
        avg_vel = sum(velocities) / len(velocities) if velocities else 80
        accent_threshold = avg_vel + 20

        # Find lowest pitch for pedal detection
        pitches = [n[1] for n in notes]
        lowest_pitch = min(pitches)

        # Convert notes to RiffNote objects
        for tick, pitch, vel, dur, ch in notes:
            # Skip very quiet notes
            if vel < self.velocity_threshold:
                continue

            # Quantize to step grid
            step = (tick - first_tick) // ticks_per_step
            duration_steps = max(1, dur // ticks_per_step)

            # Determine characteristics
            is_accent = vel >= accent_threshold
            is_dead = pitch == 0  # Some MIDI uses pitch 0 for dead notes

            # Detect muted notes (usually lower velocity, shorter duration)
            is_muted = vel < avg_vel * 0.7 and duration_steps <= 1

            riff_note = RiffNote(
                step=step,
                midi_note=pitch,
                velocity=vel,
                duration_steps=duration_steps,
                is_muted=is_muted,
                is_dead=is_dead,
                is_accent=is_accent
            )
            pattern.notes.append(riff_note)

        # Compute all derived features
        pattern.compute_features()

        return pattern

    def _import_gp_file(self, path: Path) -> list[RiffPattern]:
        """Import a Guitar Pro file and extract riff patterns.

        Args:
            path: Path to Guitar Pro file (.gp, .gp5, .gpx, etc.)

        Returns:
            List of extracted RiffPattern objects
        """
        if not HAS_GUITARPRO:
            warning(f"PyGuitarPro not installed. Cannot import {path.name}")
            return []

        try:
            song = guitarpro.parse(str(path))
        except Exception as e:
            warning(f"Failed to read Guitar Pro file {path}: {e}")
            return []

        # Extract notes from guitar/bass tracks
        notes = self._extract_gp_notes(song)
        if not notes:
            debug(f"No guitar/bass notes found in {path.name}")
            return []

        # Detect instrument from pitch range
        instrument = self._detect_instrument(notes)

        # Calculate ticks per step (GP uses 960 ticks per beat typically)
        ticks_per_beat = 960  # GP standard
        ticks_per_step = ticks_per_beat // 4  # 16th notes

        # Extract tempo from GP file
        bpm = getattr(song, 'tempo', 120)

        # Extract time signature from GP file (first measure header)
        time_sig = (4, 4)  # Default
        if hasattr(song, 'measureHeaders') and song.measureHeaders:
            header = song.measureHeaders[0]
            if hasattr(header, 'timeSignature'):
                ts = header.timeSignature
                time_sig = (ts.numerator, ts.denominator.value if hasattr(ts.denominator, 'value') else ts.denominator)

        # Segment by silence
        segments = self._segment_by_silence(notes, ticks_per_step)

        # Create patterns for each segment
        patterns = []
        for i, segment in enumerate(segments):
            pattern = self._create_pattern(
                notes=segment,
                name=f"{path.stem}_{i+1}" if len(segments) > 1 else path.stem,
                source=str(path),
                instrument=instrument,
                ticks_per_step=ticks_per_step,
                bpm=bpm,
                time_sig=time_sig,
            )
            if pattern:
                patterns.append(pattern)

        info(f"Imported {len(patterns)} riff(s) from GP file {path.name}")
        return patterns

    def _extract_gp_notes(self, song) -> list[tuple]:
        """Extract note events from Guitar Pro song.

        Looks for guitar and bass tracks and extracts all notes.

        Returns list of (tick, note, velocity, duration, channel) tuples.
        """
        notes = []

        # Guitar Pro track types we're interested in
        guitar_keywords = {"guitar", "gtr", "rhythm", "lead", "riff"}
        bass_keywords = {"bass"}

        for track_idx, track in enumerate(song.tracks):
            track_name = track.name.lower() if track.name else ""

            # Check if this is a guitar or bass track
            is_guitar = any(kw in track_name for kw in guitar_keywords)
            is_bass = any(kw in track_name for kw in bass_keywords)

            # Also check if it's a stringed instrument by checking tuning
            has_strings = hasattr(track, 'strings') and len(track.strings) > 0

            # Skip drum tracks and other non-stringed instruments
            if track.isPercussionTrack:
                continue

            # Accept guitar/bass tracks or any stringed instrument
            if not (is_guitar or is_bass or has_strings):
                continue

            current_tick = 0
            channel = track_idx

            for measure in track.measures:
                for voice in measure.voices:
                    beat_tick = current_tick

                    for beat in voice.beats:
                        # Calculate beat duration in ticks
                        # GP uses 960 ticks per quarter note
                        beat_duration = self._gp_duration_to_ticks(beat.duration)

                        for note in beat.notes:
                            # Skip rest notes
                            note_type = getattr(note, 'type', None)
                            if note_type == guitarpro.NoteType.rest:
                                continue

                            # Get string and fret value
                            string_idx = getattr(note, 'string', 1) - 1
                            fret_value = getattr(note, 'value', 0)

                            # Make sure we have valid string tuning
                            if string_idx < 0 or string_idx >= len(track.strings):
                                continue

                            # Get MIDI note value
                            string_tuning = track.strings[string_idx].value
                            midi_note = fret_value + string_tuning

                            # Get velocity (or use default)
                            velocity = getattr(note, 'velocity', 100) or 100

                            # Check for dead/muted notes (safely)
                            is_dead = note_type == guitarpro.NoteType.dead
                            effect = getattr(note, 'effect', None)
                            is_muted = getattr(effect, 'palmMute', False) if effect else False
                            is_accent = getattr(effect, 'accentuatedNote', False) if effect else False

                            # Adjust velocity based on effects
                            if is_accent:
                                velocity = min(127, velocity + 20)
                            if is_dead:
                                velocity = max(40, velocity - 30)

                            notes.append((
                                beat_tick,
                                midi_note,
                                velocity,
                                beat_duration,
                                channel
                            ))

                        beat_tick += beat_duration

                # Move to next measure
                measure_length = self._get_measure_length(measure.header)
                current_tick += measure_length

        # Sort by tick
        notes.sort(key=lambda x: x[0])
        return notes

    def _gp_duration_to_ticks(self, duration) -> int:
        """Convert Guitar Pro duration to ticks.

        GP uses 960 ticks per quarter note (beat).
        """
        base_ticks = 960 * 4  # Whole note = 3840 ticks

        # duration.value: 1=whole, 2=half, 4=quarter, 8=eighth, 16=sixteenth, etc.
        ticks = base_ticks // duration.value

        # Handle dotted notes (attribute may not exist in all GP versions)
        if getattr(duration, 'isDotted', False):
            ticks = int(ticks * 1.5)
        if getattr(duration, 'isDoubleDotted', False):
            ticks = int(ticks * 1.75)

        # Handle tuplets
        tuplet = getattr(duration, 'tuplet', None)
        if tuplet and getattr(tuplet, 'enters', 0) > 0:
            ticks = int(ticks * tuplet.times / tuplet.enters)

        return ticks

    def _get_measure_length(self, header) -> int:
        """Get the length of a measure in ticks."""
        # 960 ticks per beat, beats based on time signature
        beats_per_measure = header.timeSignature.numerator
        beat_value = header.timeSignature.denominator.value

        # Calculate ticks: 960 per quarter note, adjusted for beat value
        ticks_per_beat = (960 * 4) // beat_value
        return beats_per_measure * ticks_per_beat


class GuitarPatternImporter(RiffPatternImporter):
    """Specialized importer for guitar patterns."""

    def __init__(self, **kwargs):
        super().__init__(instrument=InstrumentType.GUITAR, **kwargs)


class BassPatternImporter(RiffPatternImporter):
    """Specialized importer for bass patterns."""

    def __init__(self, **kwargs):
        # Bass typically has lower velocity threshold
        super().__init__(
            instrument=InstrumentType.BASS,
            velocity_threshold=15,
            **kwargs
        )

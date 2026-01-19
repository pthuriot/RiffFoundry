"""Riff pattern data models for guitar and bass pattern analysis.

Supports importing MIDI/Guitar Pro files and extracting:
- Token sequences (P, F, R, X, H, D)
- Interval patterns
- Rhythm features
- Style characteristics

Similar to the drum pattern system but for melodic instruments.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
from pathlib import Path
import hashlib
import json
from datetime import datetime


class InstrumentType(str, Enum):
    """Instrument type for pattern classification."""
    GUITAR = "guitar"
    BASS = "bass"
    UNKNOWN = "unknown"


class RiffStyle(str, Enum):
    """Detected riff style."""
    DJENT = "djent"           # Syncopated, palm-muted, polyrhythmic
    GROOVE = "groove"         # Groove-based, mid-tempo
    THRASH = "thrash"         # Fast, aggressive
    CHUG = "chug"             # Steady palm-muted chugging
    MELODIC = "melodic"       # More melodic content
    BREAKDOWN = "breakdown"   # Heavy, slower, accented
    AMBIENT = "ambient"       # Sparse, sustained
    UNKNOWN = "unknown"


class RiffComplexity(str, Enum):
    """Rhythm complexity rating."""
    SIMPLE = "simple"         # Mostly quarter/eighth notes
    MODERATE = "moderate"     # Some syncopation
    COMPLEX = "complex"       # Heavy syncopation, polyrhythm


@dataclass
class RiffNote:
    """A single note in a riff pattern.

    Attributes:
        step: Position in 16th-note grid (0-based)
        midi_note: MIDI note number
        velocity: Note velocity (0-127)
        duration_steps: Duration in 16th notes
        string: Guitar string number (0=lowest, optional)
        fret: Fret number (optional)
        is_muted: Palm muted
        is_dead: Dead note (no pitch)
        is_harmonic: Harmonic
        is_accent: Accented hit
    """
    step: int
    midi_note: int
    velocity: int = 100
    duration_steps: int = 1
    string: Optional[int] = None
    fret: Optional[int] = None
    is_muted: bool = False
    is_dead: bool = False
    is_harmonic: bool = False
    is_accent: bool = False

    @property
    def is_pedal_tone(self) -> bool:
        """Check if this is likely a pedal tone (lowest pitch)."""
        # Will be determined in context of the full pattern
        return False

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "step": self.step,
            "midi_note": self.midi_note,
            "velocity": self.velocity,
            "duration_steps": self.duration_steps,
            "string": self.string,
            "fret": self.fret,
            "is_muted": self.is_muted,
            "is_dead": self.is_dead,
            "is_harmonic": self.is_harmonic,
            "is_accent": self.is_accent,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "RiffNote":
        """Create from dictionary."""
        return cls(**data)


@dataclass
class RiffPattern:
    """A single riff pattern extracted from imported MIDI.

    Contains the note data plus extracted features for style analysis
    and generation sampling.
    """
    # Identity
    pattern_id: str
    name: str
    instrument: InstrumentType = InstrumentType.GUITAR
    source_file: str = ""

    # Grid/timing
    bars: int = 1
    steps_per_bar: int = 16
    time_sig: tuple[int, int] = (4, 4)
    bpm: int = 120  # Original tempo from source file

    # Note data
    notes: list[RiffNote] = field(default_factory=list)

    # Extracted features
    token_sequence: str = ""         # e.g., "P-PF--X-P-PF--P-"
    interval_sequence: list[int] = field(default_factory=list)  # Semitone intervals
    rhythm_grid: list[int] = field(default_factory=list)  # Binary onset grid

    # Density metrics
    note_density: float = 0.0        # Notes per bar
    rest_ratio: float = 0.0          # Ratio of rests to total steps
    mute_ratio: float = 0.0          # Ratio of muted notes

    # Rhythm analysis
    pedal_runs: list[int] = field(default_factory=list)     # Consecutive pedal lengths
    accent_positions: list[int] = field(default_factory=list)  # Accent step positions
    grouping_signature: str = ""     # e.g., "3-3-2" or "4-4-4-4"
    syncopation_score: float = 0.0   # How syncopated (0-1)

    # Interval analysis
    interval_histogram: dict[int, int] = field(default_factory=dict)
    pitch_range: int = 0             # Semitones from lowest to highest
    root_note: int = 0               # Detected root (lowest common note)

    # Advanced analysis (from RiffForge)
    accent_position_histogram: dict[int, int] = field(default_factory=dict)  # 16-slot accent positions
    burst_length_distribution: dict[int, int] = field(default_factory=dict)  # Note cluster lengths
    pedal_tone_ratio: float = 0.0    # % of notes on root/pedal tone
    pitch_class_histogram: dict[int, int] = field(default_factory=dict)  # 12 pitch classes relative to root
    velocity_stats: dict[str, float] = field(default_factory=dict)  # min/max/mean/variance
    staccato_ratio: float = 0.0      # % of very short notes (1 step)
    chord_ratio: float = 0.0         # % of simultaneous notes (chords/double stops)
    accent_ratio: float = 0.0        # % of accented notes

    # Classification
    detected_style: RiffStyle = RiffStyle.UNKNOWN
    complexity: RiffComplexity = RiffComplexity.MODERATE

    # Metadata
    tags: set[str] = field(default_factory=set)
    created_at: str = ""

    def __post_init__(self):
        """Initialize computed fields."""
        if not self.created_at:
            self.created_at = datetime.now().isoformat()
        if not self.pattern_id:
            self.pattern_id = self._generate_id()

    def _generate_id(self) -> str:
        """Generate a unique ID based on content."""
        content = f"{self.source_file}:{self.name}:{self.bars}:{len(self.notes)}"
        return hashlib.md5(content.encode()).hexdigest()[:12]

    @property
    def total_steps(self) -> int:
        """Total steps in the pattern."""
        return self.bars * self.steps_per_bar

    def compute_features(self) -> None:
        """Compute all derived features from note data."""
        if not self.notes:
            return

        self._compute_rhythm_grid()
        self._compute_token_sequence()
        self._compute_intervals()
        self._compute_density_metrics()
        self._compute_rhythm_analysis()
        self._compute_advanced_analysis()
        self._detect_style()

    def _compute_rhythm_grid(self) -> None:
        """Build binary rhythm grid (onset positions)."""
        self.rhythm_grid = [0] * self.total_steps
        for note in self.notes:
            if 0 <= note.step < self.total_steps:
                self.rhythm_grid[note.step] = 1

    def _compute_token_sequence(self) -> None:
        """Convert notes to token sequence."""
        # Create step-by-step token representation
        tokens = ["-"] * self.total_steps

        # Sort notes by step
        sorted_notes = sorted(self.notes, key=lambda n: n.step)

        # Find lowest pitch (pedal reference)
        pitches = [n.midi_note for n in self.notes if not n.is_dead]
        lowest_pitch = min(pitches) if pitches else 0

        for note in sorted_notes:
            if note.step >= self.total_steps:
                continue

            if note.is_dead:
                tokens[note.step] = "D"
            elif note.is_accent:
                tokens[note.step] = "H"  # High accent
            elif note.midi_note == lowest_pitch:
                tokens[note.step] = "P"  # Pedal tone
            else:
                tokens[note.step] = "F"  # Fretted note

        # Group by bar with | separator
        bar_tokens = []
        for bar in range(self.bars):
            start = bar * self.steps_per_bar
            end = start + self.steps_per_bar
            bar_tokens.append("".join(tokens[start:end]))

        self.token_sequence = "|".join(bar_tokens)

    def _compute_intervals(self) -> None:
        """Compute interval sequence and histogram."""
        # Get pitched notes in order
        pitched = [(n.step, n.midi_note) for n in self.notes if not n.is_dead]
        pitched.sort(key=lambda x: x[0])

        if len(pitched) < 2:
            return

        # Compute intervals between consecutive notes
        intervals = []
        for i in range(1, len(pitched)):
            interval = pitched[i][1] - pitched[i-1][1]
            intervals.append(interval)

        self.interval_sequence = intervals

        # Build histogram
        self.interval_histogram = {}
        for interval in intervals:
            self.interval_histogram[interval] = self.interval_histogram.get(interval, 0) + 1

        # Pitch range
        pitches = [p[1] for p in pitched]
        self.pitch_range = max(pitches) - min(pitches)
        self.root_note = min(pitches)

    def _compute_density_metrics(self) -> None:
        """Compute density and ratio metrics."""
        total = self.total_steps

        # Note density (notes per bar)
        self.note_density = len(self.notes) / self.bars if self.bars > 0 else 0

        # Rest ratio
        onset_count = sum(self.rhythm_grid)
        self.rest_ratio = (total - onset_count) / total if total > 0 else 0

        # Mute ratio
        muted_count = sum(1 for n in self.notes if n.is_muted or n.is_dead)
        self.mute_ratio = muted_count / len(self.notes) if self.notes else 0

    def _compute_rhythm_analysis(self) -> None:
        """Analyze rhythmic patterns."""
        # Find pedal runs (consecutive lowest notes)
        pitched = [(n.step, n.midi_note) for n in self.notes if not n.is_dead]
        if not pitched:
            return

        lowest = min(p[1] for p in pitched)

        # Track consecutive pedal tones
        pedal_positions = sorted([p[0] for p in pitched if p[1] == lowest])

        runs = []
        current_run = 1
        for i in range(1, len(pedal_positions)):
            # Check if consecutive (allowing small gaps)
            gap = pedal_positions[i] - pedal_positions[i-1]
            if gap <= 2:  # Adjacent or nearly adjacent
                current_run += 1
            else:
                if current_run > 1:
                    runs.append(current_run)
                current_run = 1
        if current_run > 1:
            runs.append(current_run)

        self.pedal_runs = runs

        # Accent positions
        self.accent_positions = [n.step for n in self.notes if n.is_accent]

        # Detect grouping signature
        self._detect_grouping()

        # Syncopation score
        self._compute_syncopation()

    def _detect_grouping(self) -> None:
        """Detect rhythmic grouping pattern."""
        if not self.rhythm_grid:
            return

        # Find accent/onset clusters
        onsets = [i for i, v in enumerate(self.rhythm_grid) if v]

        if len(onsets) < 2:
            self.grouping_signature = "sparse"
            return

        # Compute gaps between onsets
        gaps = [onsets[i+1] - onsets[i] for i in range(len(onsets)-1)]

        # Look for repeated patterns in first bar
        bar_gaps = [g for i, g in enumerate(gaps) if onsets[i] < self.steps_per_bar]

        if not bar_gaps:
            self.grouping_signature = "irregular"
            return

        # Simplify to common groupings
        if all(g == 4 for g in bar_gaps):
            self.grouping_signature = "4-4-4-4"
        elif bar_gaps[:3] == [3, 3, 2] or bar_gaps[:3] == [2, 3, 3]:
            self.grouping_signature = "3-3-2"
        elif bar_gaps[:2] == [3, 3]:
            self.grouping_signature = "3-3-x"
        else:
            # Encode actual pattern
            self.grouping_signature = "-".join(str(g) for g in bar_gaps[:4])

    def _compute_syncopation(self) -> None:
        """Compute syncopation score (0-1)."""
        if not self.rhythm_grid:
            return

        # Strong positions for 4/4: beats 1, 2, 3, 4 (steps 0, 4, 8, 12)
        strong = {0, 4, 8, 12}
        # Medium positions: 8th note offbeats (steps 2, 6, 10, 14)
        medium = {2, 6, 10, 14}

        syncopated = 0
        total_onsets = 0

        for bar in range(self.bars):
            offset = bar * self.steps_per_bar
            for step in range(self.steps_per_bar):
                if self.rhythm_grid[offset + step]:
                    total_onsets += 1
                    # Check if offbeat (not on strong position)
                    if step not in strong:
                        syncopated += 0.5 if step in medium else 1.0

        self.syncopation_score = syncopated / total_onsets if total_onsets > 0 else 0

    def _compute_advanced_analysis(self) -> None:
        """Compute advanced analysis features (RiffForge-style)."""
        if not self.notes:
            return

        self._compute_accent_position_histogram()
        self._compute_burst_lengths()
        self._compute_pedal_tone_ratio()
        self._compute_pitch_class_histogram()
        self._compute_velocity_stats()
        self._compute_staccato_ratio()
        self._compute_chord_ratio()
        self._compute_accent_ratio()

    def _compute_accent_position_histogram(self) -> None:
        """Compute histogram of accent positions within each bar (16 slots)."""
        self.accent_position_histogram = {i: 0 for i in range(16)}

        for note in self.notes:
            if note.is_accent:
                # Get position within bar (0-15 for 16th notes)
                pos_in_bar = note.step % self.steps_per_bar
                if pos_in_bar < 16:
                    self.accent_position_histogram[pos_in_bar] += 1

    def _compute_burst_lengths(self) -> None:
        """Compute distribution of note burst lengths (consecutive notes before rest)."""
        self.burst_length_distribution = {}

        if not self.rhythm_grid:
            return

        current_burst = 0
        for onset in self.rhythm_grid:
            if onset:
                current_burst += 1
            else:
                if current_burst > 0:
                    self.burst_length_distribution[current_burst] = \
                        self.burst_length_distribution.get(current_burst, 0) + 1
                current_burst = 0

        # Don't forget the last burst if pattern ends with notes
        if current_burst > 0:
            self.burst_length_distribution[current_burst] = \
                self.burst_length_distribution.get(current_burst, 0) + 1

    def _compute_pedal_tone_ratio(self) -> None:
        """Compute ratio of notes on the pedal/root tone."""
        if not self.notes:
            self.pedal_tone_ratio = 0.0
            return

        # Find the root note (most common lowest pitch)
        pitches = [n.midi_note for n in self.notes if not n.is_dead and n.midi_note > 0]
        if not pitches:
            self.pedal_tone_ratio = 0.0
            return

        # Root is typically the lowest frequently occurring pitch
        lowest_pitch = min(pitches)
        self.root_note = lowest_pitch

        # Count notes on pedal tone
        pedal_count = sum(1 for p in pitches if p == lowest_pitch)
        self.pedal_tone_ratio = pedal_count / len(pitches) if pitches else 0.0

    def _compute_pitch_class_histogram(self) -> None:
        """Compute histogram of pitch classes (0-11) relative to root."""
        self.pitch_class_histogram = {i: 0 for i in range(12)}

        pitches = [n.midi_note for n in self.notes if not n.is_dead and n.midi_note > 0]
        if not pitches:
            return

        root = self.root_note if self.root_note > 0 else min(pitches)

        for pitch in pitches:
            # Get pitch class relative to root
            pc = (pitch - root) % 12
            self.pitch_class_histogram[pc] += 1

    def _compute_velocity_stats(self) -> None:
        """Compute velocity statistics (min, max, mean, variance)."""
        velocities = [n.velocity for n in self.notes if n.velocity > 0]

        if not velocities:
            self.velocity_stats = {"min": 0, "max": 0, "mean": 0, "variance": 0}
            return

        vel_min = min(velocities)
        vel_max = max(velocities)
        vel_mean = sum(velocities) / len(velocities)
        vel_variance = sum((v - vel_mean) ** 2 for v in velocities) / len(velocities)

        self.velocity_stats = {
            "min": vel_min,
            "max": vel_max,
            "mean": round(vel_mean, 2),
            "variance": round(vel_variance, 2),
        }

    def _compute_staccato_ratio(self) -> None:
        """Compute ratio of very short (staccato) notes."""
        if not self.notes:
            self.staccato_ratio = 0.0
            return

        # Staccato = duration of 1 step
        staccato_count = sum(1 for n in self.notes if n.duration_steps == 1)
        self.staccato_ratio = staccato_count / len(self.notes)

    def _compute_chord_ratio(self) -> None:
        """Compute ratio of simultaneous notes (chords/double stops)."""
        if not self.notes:
            self.chord_ratio = 0.0
            return

        # Group notes by step
        step_counts = {}
        for note in self.notes:
            step_counts[note.step] = step_counts.get(note.step, 0) + 1

        # Count steps with multiple notes
        chord_steps = sum(1 for count in step_counts.values() if count > 1)
        total_steps_with_notes = len(step_counts)

        self.chord_ratio = chord_steps / total_steps_with_notes if total_steps_with_notes > 0 else 0.0

    def _compute_accent_ratio(self) -> None:
        """Compute ratio of accented notes."""
        if not self.notes:
            self.accent_ratio = 0.0
            return

        accent_count = sum(1 for n in self.notes if n.is_accent)
        self.accent_ratio = accent_count / len(self.notes)

    def _detect_style(self) -> None:
        """Classify the riff style based on features."""
        # Default
        self.detected_style = RiffStyle.UNKNOWN
        self.complexity = RiffComplexity.MODERATE

        # Style detection heuristics

        # Djent: syncopated, muted, moderate-high density
        if (self.syncopation_score > 0.4 and
            self.mute_ratio > 0.3 and
            self.note_density > 6):
            self.detected_style = RiffStyle.DJENT
            self.complexity = RiffComplexity.COMPLEX

        # Breakdown: low syncopation, heavy accents, slower feel
        elif (self.note_density < 8 and
              len(self.accent_positions) > 2 and
              self.rest_ratio > 0.5):
            self.detected_style = RiffStyle.BREAKDOWN
            self.complexity = RiffComplexity.SIMPLE

        # Thrash: high density, less muting
        elif self.note_density > 12 and self.mute_ratio < 0.5:
            self.detected_style = RiffStyle.THRASH
            self.complexity = RiffComplexity.MODERATE

        # Chug: high mute ratio, steady rhythm
        elif self.mute_ratio > 0.6 and self.syncopation_score < 0.3:
            self.detected_style = RiffStyle.CHUG
            self.complexity = RiffComplexity.SIMPLE

        # Groove: moderate everything
        elif 0.3 < self.syncopation_score < 0.5:
            self.detected_style = RiffStyle.GROOVE
            self.complexity = RiffComplexity.MODERATE

        # Melodic: wider pitch range, less muting
        elif self.pitch_range > 12 and self.mute_ratio < 0.3:
            self.detected_style = RiffStyle.MELODIC
            self.complexity = RiffComplexity.MODERATE

        # Ambient: sparse
        elif self.note_density < 4:
            self.detected_style = RiffStyle.AMBIENT
            self.complexity = RiffComplexity.SIMPLE

    def to_dict(self) -> dict:
        """Serialize to dictionary."""
        return {
            "pattern_id": self.pattern_id,
            "name": self.name,
            "instrument": self.instrument.value,
            "source_file": self.source_file,
            "bars": self.bars,
            "steps_per_bar": self.steps_per_bar,
            "time_sig": list(self.time_sig),
            "bpm": self.bpm,
            "notes": [n.to_dict() for n in self.notes],
            "token_sequence": self.token_sequence,
            "interval_sequence": self.interval_sequence,
            "rhythm_grid": self.rhythm_grid,
            "note_density": self.note_density,
            "rest_ratio": self.rest_ratio,
            "mute_ratio": self.mute_ratio,
            "pedal_runs": self.pedal_runs,
            "accent_positions": self.accent_positions,
            "grouping_signature": self.grouping_signature,
            "syncopation_score": self.syncopation_score,
            "interval_histogram": self.interval_histogram,
            "pitch_range": self.pitch_range,
            "root_note": self.root_note,
            # Advanced analysis
            "accent_position_histogram": self.accent_position_histogram,
            "burst_length_distribution": self.burst_length_distribution,
            "pedal_tone_ratio": self.pedal_tone_ratio,
            "pitch_class_histogram": self.pitch_class_histogram,
            "velocity_stats": self.velocity_stats,
            "staccato_ratio": self.staccato_ratio,
            "chord_ratio": self.chord_ratio,
            "accent_ratio": self.accent_ratio,
            # Classification
            "detected_style": self.detected_style.value,
            "complexity": self.complexity.value,
            "tags": list(self.tags),
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "RiffPattern":
        """Deserialize from dictionary."""
        # Handle notes
        notes = [RiffNote.from_dict(n) for n in data.get("notes", [])]

        # Handle enums
        instrument = InstrumentType(data.get("instrument", "guitar"))
        style = RiffStyle(data.get("detected_style", "unknown"))
        complexity = RiffComplexity(data.get("complexity", "moderate"))

        pattern = cls(
            pattern_id=data.get("pattern_id", ""),
            name=data.get("name", ""),
            instrument=instrument,
            source_file=data.get("source_file", ""),
            bars=data.get("bars", 1),
            steps_per_bar=data.get("steps_per_bar", 16),
            time_sig=tuple(data.get("time_sig", [4, 4])),
            bpm=data.get("bpm", 120),
            notes=notes,
            token_sequence=data.get("token_sequence", ""),
            interval_sequence=data.get("interval_sequence", []),
            rhythm_grid=data.get("rhythm_grid", []),
            note_density=data.get("note_density", 0.0),
            rest_ratio=data.get("rest_ratio", 0.0),
            mute_ratio=data.get("mute_ratio", 0.0),
            pedal_runs=data.get("pedal_runs", []),
            accent_positions=data.get("accent_positions", []),
            grouping_signature=data.get("grouping_signature", ""),
            syncopation_score=data.get("syncopation_score", 0.0),
            interval_histogram=data.get("interval_histogram", {}),
            pitch_range=data.get("pitch_range", 0),
            root_note=data.get("root_note", 0),
            # Advanced analysis
            accent_position_histogram=data.get("accent_position_histogram", {}),
            burst_length_distribution=data.get("burst_length_distribution", {}),
            pedal_tone_ratio=data.get("pedal_tone_ratio", 0.0),
            pitch_class_histogram=data.get("pitch_class_histogram", {}),
            velocity_stats=data.get("velocity_stats", {}),
            staccato_ratio=data.get("staccato_ratio", 0.0),
            chord_ratio=data.get("chord_ratio", 0.0),
            accent_ratio=data.get("accent_ratio", 0.0),
            # Classification
            detected_style=style,
            complexity=complexity,
            tags=set(data.get("tags", [])),
            created_at=data.get("created_at", ""),
        )
        return pattern


@dataclass
class RiffPatternLibrary:
    """Collection of riff patterns with style aggregation.

    Can represent patterns from a single style/import or aggregated library.
    """
    name: str = "Riff Patterns"
    instrument: InstrumentType = InstrumentType.GUITAR
    patterns: list[RiffPattern] = field(default_factory=list)

    # Aggregated statistics (computed)
    style_distribution: dict[str, int] = field(default_factory=dict)
    avg_density: float = 0.0
    avg_syncopation: float = 0.0
    common_groupings: list[str] = field(default_factory=list)
    interval_aggregate: dict[int, int] = field(default_factory=dict)

    # Metadata
    source_directory: str = ""
    tags: set[str] = field(default_factory=set)
    created_at: str = ""

    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.now().isoformat()

    def add_pattern(self, pattern: RiffPattern) -> None:
        """Add a pattern to the library."""
        self.patterns.append(pattern)

    def remove_pattern(self, pattern_id: str) -> bool:
        """Remove a pattern by ID."""
        for i, p in enumerate(self.patterns):
            if p.pattern_id == pattern_id:
                self.patterns.pop(i)
                return True
        return False

    def get_pattern(self, pattern_id: str) -> Optional[RiffPattern]:
        """Get pattern by ID."""
        for p in self.patterns:
            if p.pattern_id == pattern_id:
                return p
        return None

    def get_patterns_by_style(self, style: RiffStyle) -> list[RiffPattern]:
        """Get all patterns of a given style."""
        return [p for p in self.patterns if p.detected_style == style]

    def get_patterns_by_complexity(self, complexity: RiffComplexity) -> list[RiffPattern]:
        """Get patterns by complexity."""
        return [p for p in self.patterns if p.complexity == complexity]

    def get_token_sequences(self) -> list[str]:
        """Get all token sequences for sampling."""
        return [p.token_sequence for p in self.patterns if p.token_sequence]

    def get_rhythm_grids(self) -> list[list[int]]:
        """Get all rhythm grids for sampling."""
        return [p.rhythm_grid for p in self.patterns if p.rhythm_grid]

    def compute_statistics(self) -> None:
        """Compute aggregate statistics across all patterns."""
        if not self.patterns:
            return

        # Style distribution
        self.style_distribution = {}
        for p in self.patterns:
            style = p.detected_style.value
            self.style_distribution[style] = self.style_distribution.get(style, 0) + 1

        # Averages
        self.avg_density = sum(p.note_density for p in self.patterns) / len(self.patterns)
        self.avg_syncopation = sum(p.syncopation_score for p in self.patterns) / len(self.patterns)

        # Common groupings
        grouping_counts = {}
        for p in self.patterns:
            if p.grouping_signature:
                grouping_counts[p.grouping_signature] = grouping_counts.get(p.grouping_signature, 0) + 1
        self.common_groupings = sorted(grouping_counts.keys(),
                                       key=lambda x: grouping_counts[x],
                                       reverse=True)[:5]

        # Aggregate interval histogram
        self.interval_aggregate = {}
        for p in self.patterns:
            for interval, count in p.interval_histogram.items():
                self.interval_aggregate[interval] = self.interval_aggregate.get(interval, 0) + count

    def get_statistics(self) -> dict:
        """Get statistics summary."""
        self.compute_statistics()
        return {
            "total_patterns": len(self.patterns),
            "by_style": self.style_distribution,
            "avg_density": self.avg_density,
            "avg_syncopation": self.avg_syncopation,
            "common_groupings": self.common_groupings,
            "top_intervals": dict(sorted(
                self.interval_aggregate.items(),
                key=lambda x: x[1],
                reverse=True
            )[:10]),
        }

    def save(self, path: Path | str) -> None:
        """Save library to JSON file."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)

        data = {
            "name": self.name,
            "instrument": self.instrument.value,
            "patterns": [p.to_dict() for p in self.patterns],
            "source_directory": self.source_directory,
            "tags": list(self.tags),
            "created_at": self.created_at,
        }

        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    @classmethod
    def load(cls, path: Path | str) -> "RiffPatternLibrary":
        """Load library from JSON file."""
        path = Path(path)

        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        library = cls(
            name=data.get("name", "Riff Patterns"),
            instrument=InstrumentType(data.get("instrument", "guitar")),
            source_directory=data.get("source_directory", ""),
            tags=set(data.get("tags", [])),
            created_at=data.get("created_at", ""),
        )

        for pattern_data in data.get("patterns", []):
            library.add_pattern(RiffPattern.from_dict(pattern_data))

        library.compute_statistics()
        return library

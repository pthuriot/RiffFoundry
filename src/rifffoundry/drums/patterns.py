"""Drum pattern data models and analysis.

Represents drum patterns extracted from MIDI files for use in generation.
"""

import json
from dataclasses import dataclass, field, asdict
from enum import Enum
from pathlib import Path
from typing import Any

from rifffoundry.utils.music_theory import GM_DRUM_MAP


class DrumElement(Enum):
    """Drum kit elements."""
    KICK = "kick"
    SNARE = "snare"
    HI_HAT = "hi_hat"
    RIDE = "ride"
    CRASH = "crash"
    CHINA = "china"
    TOM_HIGH = "tom_high"
    TOM_MID = "tom_mid"
    TOM_LOW = "tom_low"


class PatternType(Enum):
    """Type of drum pattern."""
    GROOVE = "groove"  # Main beat pattern
    FILL = "fill"      # Transition/fill pattern
    INTRO = "intro"    # Intro-specific pattern
    OUTRO = "outro"    # Outro-specific pattern


class DrumStyle(Enum):
    """Detected drum style."""
    STANDARD = "standard"
    HALF_TIME = "half_time"
    DOUBLE_TIME = "double_time"
    BLAST = "blast"
    SYNCOPATED = "syncopated"
    UNKNOWN = "unknown"


# Map MIDI notes to drum elements
MIDI_TO_ELEMENT = {
    35: DrumElement.KICK, 36: DrumElement.KICK,
    38: DrumElement.SNARE, 37: DrumElement.SNARE, 40: DrumElement.SNARE,
    42: DrumElement.HI_HAT, 44: DrumElement.HI_HAT, 46: DrumElement.HI_HAT,
    51: DrumElement.RIDE, 53: DrumElement.RIDE, 59: DrumElement.RIDE,
    49: DrumElement.CRASH, 57: DrumElement.CRASH, 55: DrumElement.CRASH,
    52: DrumElement.CHINA,
    50: DrumElement.TOM_HIGH, 48: DrumElement.TOM_HIGH,
    47: DrumElement.TOM_MID, 45: DrumElement.TOM_MID,
    43: DrumElement.TOM_LOW, 41: DrumElement.TOM_LOW,
}


@dataclass
class DrumHit:
    """Single drum hit."""
    step: int           # Position in pattern (0-based, 16th note grid)
    element: DrumElement
    velocity: int = 100
    is_ghost: bool = False  # Ghost note (quiet)


@dataclass
class DrumPattern:
    """A drum pattern extracted from MIDI.

    Stores the pattern as a grid of hits per element, plus metadata
    about style and usage.
    """

    pattern_id: str
    name: str

    # Pattern data
    steps: int = 16  # Pattern length in steps (16 = 1 bar at 16ths)
    hits: list[DrumHit] = field(default_factory=list)

    # Extracted features
    kick_grid: list[int] = field(default_factory=list)    # 1/0 per step
    snare_grid: list[int] = field(default_factory=list)
    hihat_grid: list[int] = field(default_factory=list)

    # Classification
    pattern_type: PatternType = PatternType.GROOVE
    detected_style: DrumStyle = DrumStyle.UNKNOWN

    # Metadata
    source_file: str = ""
    bars: int = 1
    time_sig: tuple[int, int] = (4, 4)
    bpm: int = 120  # Original tempo from source file
    tags: list[str] = field(default_factory=list)

    # Statistics
    kick_density: float = 0.0      # Kicks per bar
    snare_density: float = 0.0
    hihat_density: float = 0.0
    ghost_ratio: float = 0.0       # % of snare hits that are ghosts
    cymbal_variety: float = 0.0    # Ratio of non-hihat cymbals

    # Advanced analysis
    kick_accent_histogram: dict[int, int] = field(default_factory=dict)  # 16-slot kick positions
    snare_accent_histogram: dict[int, int] = field(default_factory=dict)  # 16-slot snare positions
    syncopation_score: float = 0.0    # How syncopated the pattern is (0-1)
    double_kick_ratio: float = 0.0    # Ratio of rapid consecutive kicks
    velocity_stats: dict[str, float] = field(default_factory=dict)  # min/max/mean/variance
    groove_consistency: float = 0.0   # How consistent across bars (0-1)

    def add_hit(self, hit: DrumHit) -> None:
        """Add a hit to the pattern."""
        self.hits.append(hit)

    def compute_grids(self) -> None:
        """Compute element grids from hits."""
        self.kick_grid = [0] * self.steps
        self.snare_grid = [0] * self.steps
        self.hihat_grid = [0] * self.steps

        for hit in self.hits:
            if hit.step < self.steps:
                if hit.element == DrumElement.KICK:
                    self.kick_grid[hit.step] = 1
                elif hit.element == DrumElement.SNARE:
                    self.snare_grid[hit.step] = 1 if not hit.is_ghost else 2
                elif hit.element == DrumElement.HI_HAT:
                    self.hihat_grid[hit.step] = 1

    def compute_statistics(self) -> None:
        """Compute pattern statistics."""
        if not self.hits:
            return

        bars = max(1, self.bars)

        # Count elements
        kicks = sum(1 for h in self.hits if h.element == DrumElement.KICK)
        snares = sum(1 for h in self.hits if h.element == DrumElement.SNARE)
        snare_ghosts = sum(1 for h in self.hits if h.element == DrumElement.SNARE and h.is_ghost)
        hihats = sum(1 for h in self.hits if h.element == DrumElement.HI_HAT)

        cymbals_total = sum(1 for h in self.hits if h.element in (
            DrumElement.HI_HAT, DrumElement.RIDE, DrumElement.CRASH, DrumElement.CHINA
        ))
        cymbals_other = cymbals_total - hihats

        self.kick_density = kicks / bars
        self.snare_density = snares / bars
        self.hihat_density = hihats / bars
        self.ghost_ratio = snare_ghosts / snares if snares > 0 else 0.0
        self.cymbal_variety = cymbals_other / cymbals_total if cymbals_total > 0 else 0.0

    def detect_style(self) -> DrumStyle:
        """Detect the drum style based on pattern features."""
        if not self.hits:
            return DrumStyle.UNKNOWN

        self.compute_grids()

        steps_per_beat = self.steps // self.time_sig[0]

        # Count snare positions
        snare_on_2_4 = False
        snare_on_3_only = False
        snare_every_beat = False

        snare_positions = [i for i, v in enumerate(self.snare_grid) if v == 1]

        if snare_positions:
            # Check for beat 2 & 4 pattern (standard backbeat)
            beat_2 = steps_per_beat * 1
            beat_4 = steps_per_beat * 3
            if beat_2 in snare_positions and beat_4 in snare_positions:
                snare_on_2_4 = True

            # Check for half-time (snare on beat 3 only)
            beat_3 = steps_per_beat * 2
            if len(snare_positions) == 1 and beat_3 in snare_positions:
                snare_on_3_only = True

            # Check for snare on every beat (double-time)
            beat_positions = [steps_per_beat * i for i in range(self.time_sig[0])]
            if all(bp in snare_positions for bp in beat_positions):
                snare_every_beat = True

        # Check for blast beat (very high density)
        if self.snare_density > 12 and self.kick_density > 12:
            self.detected_style = DrumStyle.BLAST
        elif snare_on_3_only:
            self.detected_style = DrumStyle.HALF_TIME
        elif snare_every_beat and self.snare_density > 6:
            self.detected_style = DrumStyle.DOUBLE_TIME
        elif snare_on_2_4:
            # Check for syncopation in kick
            kick_off_beats = sum(1 for i, v in enumerate(self.kick_grid)
                                if v == 1 and i % steps_per_beat != 0)
            if kick_off_beats > self.kick_density * 0.5:
                self.detected_style = DrumStyle.SYNCOPATED
            else:
                self.detected_style = DrumStyle.STANDARD
        else:
            self.detected_style = DrumStyle.UNKNOWN

        return self.detected_style

    def detect_pattern_type(self) -> PatternType:
        """Detect if this is a groove, fill, intro, or outro."""
        # Check for fill indicators
        tom_hits = sum(1 for h in self.hits if h.element in (
            DrumElement.TOM_HIGH, DrumElement.TOM_MID, DrumElement.TOM_LOW
        ))
        total_hits = len(self.hits)

        if total_hits > 0:
            tom_ratio = tom_hits / total_hits

            # High tom ratio suggests fill
            if tom_ratio > 0.3:
                self.pattern_type = PatternType.FILL
            # Very sparse with crash might be intro/outro
            elif total_hits < 4 and any(h.element == DrumElement.CRASH for h in self.hits):
                self.pattern_type = PatternType.INTRO
            else:
                self.pattern_type = PatternType.GROOVE

        return self.pattern_type

    def compute_advanced_analysis(self) -> None:
        """Compute advanced analysis features."""
        if not self.hits:
            return

        self._compute_accent_histograms()
        self._compute_syncopation()
        self._compute_double_kick_ratio()
        self._compute_velocity_stats()
        self._compute_groove_consistency()

    def _compute_accent_histograms(self) -> None:
        """Compute histograms of kick and snare positions within each bar."""
        self.kick_accent_histogram = {i: 0 for i in range(16)}
        self.snare_accent_histogram = {i: 0 for i in range(16)}

        steps_per_bar = self.steps // max(1, self.bars)

        for hit in self.hits:
            pos_in_bar = hit.step % steps_per_bar
            if pos_in_bar < 16:
                if hit.element == DrumElement.KICK:
                    self.kick_accent_histogram[pos_in_bar] += 1
                elif hit.element == DrumElement.SNARE and not hit.is_ghost:
                    self.snare_accent_histogram[pos_in_bar] += 1

    def _compute_syncopation(self) -> None:
        """Compute syncopation score for the drum pattern."""
        if not self.kick_grid:
            self.syncopation_score = 0.0
            return

        steps_per_bar = self.steps // max(1, self.bars)
        steps_per_beat = steps_per_bar // self.time_sig[0]

        # Strong positions: downbeats
        strong = set(range(0, steps_per_bar, steps_per_beat))
        # Medium positions: upbeats
        medium = set(range(steps_per_beat // 2, steps_per_bar, steps_per_beat))

        syncopated = 0
        total_kicks = 0

        for bar in range(self.bars):
            offset = bar * steps_per_bar
            for step in range(steps_per_bar):
                idx = offset + step
                if idx < len(self.kick_grid) and self.kick_grid[idx]:
                    total_kicks += 1
                    if step not in strong:
                        syncopated += 0.5 if step in medium else 1.0

        self.syncopation_score = syncopated / total_kicks if total_kicks > 0 else 0.0

    def _compute_double_kick_ratio(self) -> None:
        """Compute ratio of rapid consecutive kicks (double kick patterns)."""
        if not self.kick_grid:
            self.double_kick_ratio = 0.0
            return

        kicks = [i for i, v in enumerate(self.kick_grid) if v]
        if len(kicks) < 2:
            self.double_kick_ratio = 0.0
            return

        # Count consecutive kicks (adjacent steps)
        consecutive = 0
        for i in range(1, len(kicks)):
            if kicks[i] - kicks[i-1] == 1:
                consecutive += 1

        self.double_kick_ratio = consecutive / (len(kicks) - 1) if len(kicks) > 1 else 0.0

    def _compute_velocity_stats(self) -> None:
        """Compute velocity statistics across all hits."""
        velocities = [h.velocity for h in self.hits if h.velocity > 0]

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

    def _compute_groove_consistency(self) -> None:
        """Compute how consistent the pattern is across bars."""
        if self.bars < 2 or not self.kick_grid:
            self.groove_consistency = 1.0  # Single bar is perfectly consistent
            return

        steps_per_bar = self.steps // self.bars

        # Compare each bar to the first bar
        first_bar_kick = self.kick_grid[:steps_per_bar]
        first_bar_snare = self.snare_grid[:steps_per_bar] if self.snare_grid else []
        first_bar_hihat = self.hihat_grid[:steps_per_bar] if self.hihat_grid else []

        total_matches = 0
        total_comparisons = 0

        for bar in range(1, self.bars):
            offset = bar * steps_per_bar
            end = offset + steps_per_bar

            # Compare kick patterns
            for i, val in enumerate(first_bar_kick):
                if offset + i < len(self.kick_grid):
                    total_comparisons += 1
                    if self.kick_grid[offset + i] == val:
                        total_matches += 1

            # Compare snare patterns
            if first_bar_snare:
                for i, val in enumerate(first_bar_snare):
                    if offset + i < len(self.snare_grid):
                        total_comparisons += 1
                        if self.snare_grid[offset + i] == val:
                            total_matches += 1

        self.groove_consistency = total_matches / total_comparisons if total_comparisons > 0 else 1.0

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "pattern_id": self.pattern_id,
            "name": self.name,
            "steps": self.steps,
            "hits": [
                {
                    "step": h.step,
                    "element": h.element.value,
                    "velocity": h.velocity,
                    "is_ghost": h.is_ghost,
                }
                for h in self.hits
            ],
            "kick_grid": self.kick_grid,
            "snare_grid": self.snare_grid,
            "hihat_grid": self.hihat_grid,
            "pattern_type": self.pattern_type.value,
            "detected_style": self.detected_style.value,
            "source_file": self.source_file,
            "bars": self.bars,
            "time_sig": list(self.time_sig),
            "bpm": self.bpm,
            "tags": self.tags,
            "kick_density": self.kick_density,
            "snare_density": self.snare_density,
            "hihat_density": self.hihat_density,
            "ghost_ratio": self.ghost_ratio,
            "cymbal_variety": self.cymbal_variety,
            # Advanced analysis
            "kick_accent_histogram": self.kick_accent_histogram,
            "snare_accent_histogram": self.snare_accent_histogram,
            "syncopation_score": self.syncopation_score,
            "double_kick_ratio": self.double_kick_ratio,
            "velocity_stats": self.velocity_stats,
            "groove_consistency": self.groove_consistency,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DrumPattern":
        """Create from dictionary."""
        pattern = cls(
            pattern_id=data["pattern_id"],
            name=data["name"],
            steps=data.get("steps", 16),
            source_file=data.get("source_file", ""),
            bars=data.get("bars", 1),
            time_sig=tuple(data.get("time_sig", [4, 4])),
            bpm=data.get("bpm", 120),
            tags=data.get("tags", []),
        )

        # Restore hits
        for h in data.get("hits", []):
            pattern.hits.append(DrumHit(
                step=h["step"],
                element=DrumElement(h["element"]),
                velocity=h.get("velocity", 100),
                is_ghost=h.get("is_ghost", False),
            ))

        # Restore grids
        pattern.kick_grid = data.get("kick_grid", [])
        pattern.snare_grid = data.get("snare_grid", [])
        pattern.hihat_grid = data.get("hihat_grid", [])

        # Restore classification
        pattern.pattern_type = PatternType(data.get("pattern_type", "groove"))
        pattern.detected_style = DrumStyle(data.get("detected_style", "unknown"))

        # Restore statistics
        pattern.kick_density = data.get("kick_density", 0.0)
        pattern.snare_density = data.get("snare_density", 0.0)
        pattern.hihat_density = data.get("hihat_density", 0.0)
        pattern.ghost_ratio = data.get("ghost_ratio", 0.0)
        pattern.cymbal_variety = data.get("cymbal_variety", 0.0)

        # Restore advanced analysis
        pattern.kick_accent_histogram = {
            int(k): v for k, v in data.get("kick_accent_histogram", {}).items()
        }
        pattern.snare_accent_histogram = {
            int(k): v for k, v in data.get("snare_accent_histogram", {}).items()
        }
        pattern.syncopation_score = data.get("syncopation_score", 0.0)
        pattern.double_kick_ratio = data.get("double_kick_ratio", 0.0)
        pattern.velocity_stats = data.get("velocity_stats", {})
        pattern.groove_consistency = data.get("groove_consistency", 0.0)

        return pattern


@dataclass
class DrumPatternLibrary:
    """Collection of drum patterns.

    Stores patterns organized by style and type for easy sampling.
    """

    name: str = "Drum Pattern Library"
    patterns: list[DrumPattern] = field(default_factory=list)

    def add_pattern(self, pattern: DrumPattern) -> None:
        """Add a pattern to the library."""
        self.patterns.append(pattern)

    def remove_pattern(self, pattern_id: str) -> bool:
        """Remove a pattern by ID."""
        for i, p in enumerate(self.patterns):
            if p.pattern_id == pattern_id:
                del self.patterns[i]
                return True
        return False

    def get_pattern(self, pattern_id: str) -> DrumPattern | None:
        """Get a pattern by ID."""
        for p in self.patterns:
            if p.pattern_id == pattern_id:
                return p
        return None

    def get_patterns_by_style(self, style: DrumStyle) -> list[DrumPattern]:
        """Get all patterns matching a style."""
        return [p for p in self.patterns if p.detected_style == style]

    def get_patterns_by_type(self, pattern_type: PatternType) -> list[DrumPattern]:
        """Get all patterns matching a type."""
        return [p for p in self.patterns if p.pattern_type == pattern_type]

    def get_grooves(self, style: DrumStyle | None = None) -> list[DrumPattern]:
        """Get groove patterns, optionally filtered by style."""
        grooves = self.get_patterns_by_type(PatternType.GROOVE)
        if style:
            grooves = [p for p in grooves if p.detected_style == style]
        return grooves

    def get_fills(self) -> list[DrumPattern]:
        """Get all fill patterns."""
        return self.get_patterns_by_type(PatternType.FILL)

    def get_kick_patterns(self, style: DrumStyle | None = None) -> list[list[int]]:
        """Get just the kick grids for sampling."""
        patterns = self.get_grooves(style) if style else self.patterns
        return [p.kick_grid for p in patterns if p.kick_grid]

    def get_snare_patterns(self, style: DrumStyle | None = None) -> list[list[int]]:
        """Get just the snare grids for sampling."""
        patterns = self.get_grooves(style) if style else self.patterns
        return [p.snare_grid for p in patterns if p.snare_grid]

    def get_hihat_patterns(self, style: DrumStyle | None = None) -> list[list[int]]:
        """Get just the hi-hat grids for sampling."""
        patterns = self.get_grooves(style) if style else self.patterns
        return [p.hihat_grid for p in patterns if p.hihat_grid]

    def get_patterns_by_time_sig(self, time_sig: tuple[int, int]) -> list[DrumPattern]:
        """Get all patterns matching a time signature."""
        return [p for p in self.patterns if p.time_sig == time_sig]

    def get_grooves_by_time_sig(
        self,
        time_sig: tuple[int, int],
        style: DrumStyle | None = None
    ) -> list[DrumPattern]:
        """Get groove patterns matching time signature, optionally filtered by style."""
        grooves = self.get_patterns_by_time_sig(time_sig)
        grooves = [p for p in grooves if p.pattern_type == PatternType.GROOVE]
        if style:
            grooves = [p for p in grooves if p.detected_style == style]
        return grooves

    def save(self, path: Path | str) -> None:
        """Save library to JSON file."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)

        data = {
            "name": self.name,
            "pattern_count": len(self.patterns),
            "patterns": [p.to_dict() for p in self.patterns],
        }

        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    @classmethod
    def load(cls, path: Path | str) -> "DrumPatternLibrary":
        """Load library from JSON file."""
        path = Path(path)

        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        library = cls(name=data.get("name", "Drum Pattern Library"))

        for p_data in data.get("patterns", []):
            pattern = DrumPattern.from_dict(p_data)
            library.add_pattern(pattern)

        return library

    def get_statistics(self) -> dict[str, Any]:
        """Get library statistics."""
        styles = {}
        types = {}

        for p in self.patterns:
            style = p.detected_style.value
            styles[style] = styles.get(style, 0) + 1

            ptype = p.pattern_type.value
            types[ptype] = types.get(ptype, 0) + 1

        return {
            "total_patterns": len(self.patterns),
            "by_style": styles,
            "by_type": types,
            "avg_kick_density": sum(p.kick_density for p in self.patterns) / len(self.patterns) if self.patterns else 0,
            "avg_snare_density": sum(p.snare_density for p in self.patterns) / len(self.patterns) if self.patterns else 0,
        }

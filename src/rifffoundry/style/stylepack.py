"""Style Pack - aggregate style features from references.

A StylePack captures the statistical signature of a set of reference
MIDI files or sections. Used for:
- Guiding generation to match a style
- Novelty gating to ensure output is distinct from references
"""

import json
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any

from rifffoundry.core.models import Section
from rifffoundry.style.features import (
    StyleFeatures,
    RhythmFeatures,
    PitchFeatures,
    ArticulationFeatures,
    FeatureExtractor,
)
from rifffoundry.utils.paths import get_stylepacks_dir
from rifffoundry.utils.debug_logger import info, debug


@dataclass
class StylePack:
    """Aggregated style from multiple references.

    Contains averaged features plus distributions for sampling.
    """

    name: str
    description: str = ""

    # Aggregated features (averaged across references)
    rhythm: RhythmFeatures = field(default_factory=RhythmFeatures)
    pitch: PitchFeatures = field(default_factory=PitchFeatures)
    articulation: ArticulationFeatures = field(default_factory=ArticulationFeatures)

    # Token distribution for generator blending
    token_distribution: dict[str, float] = field(default_factory=dict)

    # Individual reference fingerprints (for novelty gating)
    reference_fingerprints: list[dict[str, Any]] = field(default_factory=list)

    # Metadata
    reference_count: int = 0
    total_bars_analyzed: int = 0

    def add_reference(self, section: Section) -> None:
        """Add a reference section to the style pack.

        Args:
            section: Section to analyze and incorporate
        """
        extractor = FeatureExtractor()
        features = extractor.extract_from_section(section)

        # Store fingerprint for novelty checking
        fingerprint = self._create_fingerprint(features)
        self.reference_fingerprints.append(fingerprint)

        # Update aggregated features
        self._blend_features(features)

        self.reference_count += 1
        self.total_bars_analyzed += section.bars

        debug(f"Added reference to style pack: {section.section_id}")

    def _create_fingerprint(self, features: StyleFeatures) -> dict[str, Any]:
        """Create a fingerprint for novelty checking.

        Returns:
            Dictionary of key features for comparison
        """
        return {
            "notes_per_bar": features.rhythm.notes_per_bar,
            "rest_ratio": features.rhythm.rest_ratio,
            "grouping": features.rhythm.detected_grouping,
            "pitch_histogram": features.pitch.pitch_class_histogram,
            "interval_histogram": features.pitch.interval_histogram,
            "staccato_ratio": features.articulation.staccato_ratio,
            "palm_mute_ratio": features.articulation.palm_mute_ratio,
        }

    def _blend_features(self, new_features: StyleFeatures) -> None:
        """Blend new features into aggregated features.

        Uses running average approach.
        """
        n = self.reference_count
        weight_new = 1.0 / (n + 1)
        weight_old = n / (n + 1) if n > 0 else 0

        # Rhythm blending
        self.rhythm.notes_per_bar = (
            weight_old * self.rhythm.notes_per_bar +
            weight_new * new_features.rhythm.notes_per_bar
        )
        self.rhythm.rest_ratio = (
            weight_old * self.rhythm.rest_ratio +
            weight_new * new_features.rhythm.rest_ratio
        )
        self.rhythm.avg_run_length = (
            weight_old * self.rhythm.avg_run_length +
            weight_new * new_features.rhythm.avg_run_length
        )
        self.rhythm.accent_density = (
            weight_old * self.rhythm.accent_density +
            weight_new * new_features.rhythm.accent_density
        )

        # Blend run length distribution
        self._blend_histogram(
            self.rhythm.run_length_distribution,
            new_features.rhythm.run_length_distribution,
            weight_old, weight_new,
        )

        # Pitch blending
        self.pitch.avg_pitch = (
            weight_old * self.pitch.avg_pitch +
            weight_new * new_features.pitch.avg_pitch
        )
        self.pitch.step_movement_ratio = (
            weight_old * self.pitch.step_movement_ratio +
            weight_new * new_features.pitch.step_movement_ratio
        )
        self.pitch.repeated_note_ratio = (
            weight_old * self.pitch.repeated_note_ratio +
            weight_new * new_features.pitch.repeated_note_ratio
        )

        self._blend_histogram(
            self.pitch.pitch_class_histogram,
            new_features.pitch.pitch_class_histogram,
            weight_old, weight_new,
        )
        self._blend_histogram(
            self.pitch.interval_histogram,
            new_features.pitch.interval_histogram,
            weight_old, weight_new,
        )

        # Articulation blending
        self.articulation.avg_duration = (
            weight_old * self.articulation.avg_duration +
            weight_new * new_features.articulation.avg_duration
        )
        self.articulation.staccato_ratio = (
            weight_old * self.articulation.staccato_ratio +
            weight_new * new_features.articulation.staccato_ratio
        )
        self.articulation.palm_mute_ratio = (
            weight_old * self.articulation.palm_mute_ratio +
            weight_new * new_features.articulation.palm_mute_ratio
        )
        self.articulation.accent_ratio = (
            weight_old * self.articulation.accent_ratio +
            weight_new * new_features.articulation.accent_ratio
        )

        self._blend_histogram(
            self.articulation.duration_histogram,
            new_features.articulation.duration_histogram,
            weight_old, weight_new,
        )

    def _blend_histogram(
        self,
        target: dict,
        source: dict,
        weight_old: float,
        weight_new: float,
    ) -> None:
        """Blend a histogram into target.

        Args:
            target: Target histogram (modified in place)
            source: Source histogram
            weight_old: Weight for existing values
            weight_new: Weight for new values
        """
        all_keys = set(target.keys()) | set(source.keys())
        for key in all_keys:
            old_val = target.get(key, 0.0)
            new_val = source.get(key, 0.0)
            target[key] = weight_old * old_val + weight_new * new_val

        # Renormalize
        total = sum(target.values())
        if total > 0:
            for key in target:
                target[key] /= total

    def check_novelty(
        self,
        section: Section,
        threshold: float = 0.85,
    ) -> tuple[bool, float]:
        """Check if a section is sufficiently novel vs references.

        Args:
            section: Section to check
            threshold: Similarity threshold (reject if above)

        Returns:
            (is_novel, max_similarity)
        """
        if not self.reference_fingerprints:
            return True, 0.0

        extractor = FeatureExtractor()
        features = extractor.extract_from_section(section)
        fingerprint = self._create_fingerprint(features)

        max_sim = 0.0
        for ref_fp in self.reference_fingerprints:
            sim = self._fingerprint_similarity(fingerprint, ref_fp)
            max_sim = max(max_sim, sim)

        is_novel = max_sim < threshold
        return is_novel, max_sim

    def _fingerprint_similarity(
        self,
        a: dict[str, Any],
        b: dict[str, Any],
    ) -> float:
        """Calculate similarity between fingerprints."""
        scores = []

        # Scalar values
        for key in ["notes_per_bar", "rest_ratio", "staccato_ratio", "palm_mute_ratio"]:
            if key in a and key in b:
                diff = abs(a[key] - b[key])
                scores.append(1.0 - min(1.0, diff))

        # Histograms
        for key in ["pitch_histogram", "interval_histogram"]:
            if key in a and key in b:
                hist_a = a[key]
                hist_b = b[key]
                if hist_a and hist_b:
                    all_keys = set(hist_a.keys()) | set(hist_b.keys())
                    intersection = sum(
                        min(hist_a.get(k, 0), hist_b.get(k, 0))
                        for k in all_keys
                    )
                    scores.append(intersection)

        return sum(scores) / len(scores) if scores else 0.0

    def save(self, path: Path | str | None = None) -> Path:
        """Save style pack to JSON file.

        Args:
            path: Optional output path (defaults to StylePacks dir)

        Returns:
            Path where file was saved
        """
        if path is None:
            path = get_stylepacks_dir() / f"{self.name}.json"
        else:
            path = Path(path)

        path.parent.mkdir(parents=True, exist_ok=True)

        data = {
            "name": self.name,
            "description": self.description,
            "rhythm": asdict(self.rhythm),
            "pitch": asdict(self.pitch),
            "articulation": asdict(self.articulation),
            "token_distribution": self.token_distribution,
            "reference_fingerprints": self.reference_fingerprints,
            "reference_count": self.reference_count,
            "total_bars_analyzed": self.total_bars_analyzed,
        }

        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

        info(f"Saved style pack: {path}")
        return path

    @classmethod
    def load(cls, path: Path | str) -> "StylePack":
        """Load style pack from JSON file.

        Args:
            path: Path to JSON file

        Returns:
            Loaded StylePack
        """
        path = Path(path)

        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        pack = cls(
            name=data["name"],
            description=data.get("description", ""),
        )

        # Restore features
        if "rhythm" in data:
            pack.rhythm = RhythmFeatures(**data["rhythm"])
        if "pitch" in data:
            pack.pitch = PitchFeatures(**data["pitch"])
        if "articulation" in data:
            pack.articulation = ArticulationFeatures(**data["articulation"])

        pack.token_distribution = data.get("token_distribution", {})
        pack.reference_fingerprints = data.get("reference_fingerprints", [])
        pack.reference_count = data.get("reference_count", 0)
        pack.total_bars_analyzed = data.get("total_bars_analyzed", 0)

        info(f"Loaded style pack: {path}")
        return pack


def list_style_packs() -> list[Path]:
    """List available style packs.

    Returns:
        List of paths to style pack JSON files
    """
    packs_dir = get_stylepacks_dir()
    if not packs_dir.exists():
        return []

    return list(packs_dir.glob("*.json"))


def build_stylepack_from_all_libraries(
    guitar_library: Any = None,
    bass_library: Any = None,
    drum_library: Any = None,
    name: str = "Combined Style"
) -> StylePack:
    """Build a StylePack from all pattern libraries.

    Aggregates features from guitar, bass, and drum patterns.

    Args:
        guitar_library: RiffPatternLibrary for guitar
        bass_library: RiffPatternLibrary for bass
        drum_library: DrumPatternLibrary for drums
        name: Name for the style pack

    Returns:
        StylePack with aggregated features from all libraries
    """
    pack = StylePack(name=name)

    total_patterns = 0
    total_bars = 0

    # Aggregate from guitar patterns (intervals, pitch, rhythm)
    if guitar_library and hasattr(guitar_library, 'patterns') and guitar_library.patterns:
        _aggregate_riff_patterns(pack, guitar_library.patterns)
        total_patterns += len(guitar_library.patterns)
        total_bars += sum(p.bars for p in guitar_library.patterns if hasattr(p, 'bars'))

    # Aggregate from bass patterns (similar features)
    if bass_library and hasattr(bass_library, 'patterns') and bass_library.patterns:
        _aggregate_riff_patterns(pack, bass_library.patterns)
        total_patterns += len(bass_library.patterns)
        total_bars += sum(p.bars for p in bass_library.patterns if hasattr(p, 'bars'))

    # Aggregate from drum patterns (rhythm, accents, syncopation)
    if drum_library and hasattr(drum_library, 'patterns') and drum_library.patterns:
        _aggregate_drum_patterns(pack, drum_library.patterns)
        total_patterns += len(drum_library.patterns)
        total_bars += sum(p.bars for p in drum_library.patterns if hasattr(p, 'bars'))

    pack.reference_count = total_patterns
    pack.total_bars_analyzed = total_bars
    pack.description = f"Auto-generated from {total_patterns} patterns"

    info(f"Built style pack from {total_patterns} patterns (all libraries): {name}")
    return pack


def _aggregate_riff_patterns(pack: StylePack, patterns: list) -> None:
    """Aggregate features from riff patterns (guitar/bass) into style pack."""
    if not patterns:
        return

    for pattern in patterns:
        # Interval histogram
        if hasattr(pattern, 'interval_histogram') and pattern.interval_histogram:
            for interval, freq in pattern.interval_histogram.items():
                key = int(interval)
                current = pack.pitch.interval_histogram.get(key, 0)
                pack.pitch.interval_histogram[key] = current + freq

        # Pitch class histogram
        if hasattr(pattern, 'pitch_class_histogram') and pattern.pitch_class_histogram:
            for pc, freq in pattern.pitch_class_histogram.items():
                key = int(pc)
                current = pack.pitch.pitch_class_histogram.get(key, 0)
                pack.pitch.pitch_class_histogram[key] = current + freq

        # Accent position histogram
        if hasattr(pattern, 'accent_position_histogram') and pattern.accent_position_histogram:
            for pos, freq in pattern.accent_position_histogram.items():
                key = int(pos)
                current = pack.rhythm.run_length_distribution.get(key, 0)
                pack.rhythm.run_length_distribution[key] = current + freq

        # Scalar metrics (accumulate for averaging later)
        if hasattr(pattern, 'note_density'):
            pack.rhythm.notes_per_bar += pattern.note_density

        if hasattr(pattern, 'staccato_ratio'):
            pack.articulation.staccato_ratio += pattern.staccato_ratio

        if hasattr(pattern, 'accent_ratio'):
            pack.articulation.accent_ratio += pattern.accent_ratio

        if hasattr(pattern, 'velocity_stats') and pattern.velocity_stats:
            pack.articulation.avg_velocity += pattern.velocity_stats.get('mean', 80)

    # Normalize histograms
    _normalize_histogram(pack.pitch.interval_histogram)
    _normalize_histogram(pack.pitch.pitch_class_histogram)
    _normalize_histogram(pack.rhythm.run_length_distribution)

    # Average scalar values
    n = len(patterns)
    if n > 0:
        pack.rhythm.notes_per_bar /= n
        pack.articulation.staccato_ratio /= n
        pack.articulation.accent_ratio /= n
        pack.articulation.avg_velocity /= n


def _aggregate_drum_patterns(pack: StylePack, patterns: list) -> None:
    """Aggregate features from drum patterns into style pack."""
    if not patterns:
        return

    total_syncopation = 0.0
    total_double_kick = 0.0
    total_groove_consistency = 0.0
    count = 0

    for pattern in patterns:
        count += 1

        # Kick accent histogram -> influences rhythm accent positions
        if hasattr(pattern, 'kick_accent_histogram') and pattern.kick_accent_histogram:
            for pos, freq in pattern.kick_accent_histogram.items():
                key = int(pos)
                current = pack.rhythm.run_length_distribution.get(key, 0)
                pack.rhythm.run_length_distribution[key] = current + freq

        # Snare accent histogram
        if hasattr(pattern, 'snare_accent_histogram') and pattern.snare_accent_histogram:
            # Snare positions inform accent placement
            for pos, freq in pattern.snare_accent_histogram.items():
                if int(pos) not in pack.rhythm.accent_positions:
                    pack.rhythm.accent_positions.append(int(pos))

        # Syncopation score
        if hasattr(pattern, 'syncopation_score'):
            total_syncopation += pattern.syncopation_score

        # Double kick ratio
        if hasattr(pattern, 'double_kick_ratio'):
            total_double_kick += pattern.double_kick_ratio

        # Groove consistency
        if hasattr(pattern, 'groove_consistency'):
            total_groove_consistency += pattern.groove_consistency

        # Velocity stats
        if hasattr(pattern, 'velocity_stats') and pattern.velocity_stats:
            pack.articulation.avg_velocity += pattern.velocity_stats.get('mean', 80)

    # Normalize and average
    _normalize_histogram(pack.rhythm.run_length_distribution)

    if count > 0:
        # Store drum-specific averages (could add to pack if needed)
        pack.rhythm.accent_density = total_syncopation / count
        # Keep top accent positions
        pack.rhythm.accent_positions = pack.rhythm.accent_positions[:8]


def _normalize_histogram(histogram: dict) -> None:
    """Normalize histogram values to sum to 1.0."""
    if not histogram:
        return
    total = sum(histogram.values())
    if total > 0:
        for key in histogram:
            histogram[key] /= total


def build_stylepack_from_library(library: Any, name: str = "Library Style") -> StylePack:
    """Build a StylePack from a RiffPatternLibrary.

    Aggregates features from all patterns in the library to create
    a style guide for generation.

    Args:
        library: RiffPatternLibrary with imported patterns
        name: Name for the style pack

    Returns:
        StylePack with aggregated features
    """
    pack = StylePack(
        name=name,
        description=f"Auto-generated from {len(library.patterns)} patterns",
    )

    if not library.patterns:
        return pack

    # Aggregate features from all patterns
    all_intervals: dict[int, float] = {}
    all_pitch_classes: dict[int, float] = {}
    all_accent_positions: dict[int, float] = {}

    total_notes_per_bar = 0.0
    total_rest_ratio = 0.0
    total_staccato_ratio = 0.0
    total_accent_ratio = 0.0
    total_velocity_mean = 0.0
    total_velocity_variance = 0.0

    count = 0
    for pattern in library.patterns:
        count += 1

        # Interval histogram
        if hasattr(pattern, 'interval_histogram') and pattern.interval_histogram:
            for interval, freq in pattern.interval_histogram.items():
                key = int(interval)
                all_intervals[key] = all_intervals.get(key, 0) + freq

        # Pitch class histogram
        if hasattr(pattern, 'pitch_class_histogram') and pattern.pitch_class_histogram:
            for pc, freq in pattern.pitch_class_histogram.items():
                key = int(pc)
                all_pitch_classes[key] = all_pitch_classes.get(key, 0) + freq

        # Accent position histogram
        if hasattr(pattern, 'accent_position_histogram') and pattern.accent_position_histogram:
            for pos, freq in pattern.accent_position_histogram.items():
                key = int(pos)
                all_accent_positions[key] = all_accent_positions.get(key, 0) + freq

        # Density metrics
        if hasattr(pattern, 'note_density'):
            total_notes_per_bar += pattern.note_density

        # Derived from rhythm_grid
        if hasattr(pattern, 'rhythm_grid') and pattern.rhythm_grid:
            active = sum(1 for v in pattern.rhythm_grid if v)
            total_rest_ratio += 1.0 - (active / len(pattern.rhythm_grid))

        # Articulation
        if hasattr(pattern, 'staccato_ratio'):
            total_staccato_ratio += pattern.staccato_ratio

        if hasattr(pattern, 'accent_ratio'):
            total_accent_ratio += pattern.accent_ratio

        # Velocity stats
        if hasattr(pattern, 'velocity_stats') and pattern.velocity_stats:
            total_velocity_mean += pattern.velocity_stats.get('mean', 80)
            total_velocity_variance += pattern.velocity_stats.get('variance', 100)

    # Normalize histograms
    if all_intervals:
        total = sum(all_intervals.values())
        pack.pitch.interval_histogram = {k: v / total for k, v in all_intervals.items()}

    if all_pitch_classes:
        total = sum(all_pitch_classes.values())
        pack.pitch.pitch_class_histogram = {k: v / total for k, v in all_pitch_classes.items()}

    if all_accent_positions:
        total = sum(all_accent_positions.values())
        # Store as accent_positions list (positions with high frequency)
        sorted_positions = sorted(all_accent_positions.items(), key=lambda x: -x[1])
        pack.rhythm.accent_positions = [pos for pos, _ in sorted_positions[:8]]
        # Also store as run_length_distribution for general rhythm guidance
        pack.rhythm.run_length_distribution = {k: v / total for k, v in all_accent_positions.items()}

    # Average scalar values
    if count > 0:
        pack.rhythm.notes_per_bar = total_notes_per_bar / count
        pack.rhythm.rest_ratio = total_rest_ratio / count
        pack.rhythm.accent_density = total_accent_ratio / count

        pack.articulation.staccato_ratio = total_staccato_ratio / count
        pack.articulation.accent_ratio = total_accent_ratio / count
        pack.articulation.avg_velocity = total_velocity_mean / count
        pack.articulation.dynamic_variance = (total_velocity_variance / count) ** 0.5

    pack.reference_count = count
    pack.total_bars_analyzed = sum(p.bars for p in library.patterns if hasattr(p, 'bars'))

    info(f"Built style pack from {count} patterns: {name}")
    return pack

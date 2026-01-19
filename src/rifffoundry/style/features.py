"""Feature extraction for style packs.

Extracts statistical features from MIDI files and sections for:
- Guiding generation parameters
- Novelty gating (prevent copying references)
- Style matching and comparison

No ML required - uses simple distributions and histograms.
"""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Any

from rifffoundry.core.models import Section, Event, EventType


@dataclass
class RhythmFeatures:
    """Extracted rhythm features."""

    # Density metrics
    notes_per_bar: float = 0.0
    rest_ratio: float = 0.0
    active_step_ratio: float = 0.0

    # Grouping analysis
    detected_grouping: list[int] = field(default_factory=list)
    grouping_confidence: float = 0.0

    # Run lengths
    avg_run_length: float = 0.0
    max_run_length: int = 0
    run_length_distribution: dict[int, float] = field(default_factory=dict)

    # Accent patterns
    accent_positions: list[int] = field(default_factory=list)
    accent_density: float = 0.0


@dataclass
class PitchFeatures:
    """Extracted pitch features."""

    # Note distribution
    pitch_class_histogram: dict[int, float] = field(default_factory=dict)
    interval_histogram: dict[int, float] = field(default_factory=dict)

    # Range metrics
    pitch_range: int = 0
    avg_pitch: float = 0.0
    pitch_centroid: float = 0.0

    # Melodic movement
    step_movement_ratio: float = 0.0  # Stepwise vs leaps
    ascending_ratio: float = 0.0
    repeated_note_ratio: float = 0.0


@dataclass
class ArticulationFeatures:
    """Extracted articulation features."""

    # Duration distribution
    avg_duration: float = 0.0
    duration_histogram: dict[int, float] = field(default_factory=dict)
    staccato_ratio: float = 0.0  # Duration <= 1 step

    # Velocity
    avg_velocity: float = 0.0
    velocity_range: int = 0
    dynamic_variance: float = 0.0

    # Tags/techniques
    palm_mute_ratio: float = 0.0
    dead_note_ratio: float = 0.0
    accent_ratio: float = 0.0


@dataclass
class StyleFeatures:
    """Complete feature set for a section or style pack."""

    rhythm: RhythmFeatures = field(default_factory=RhythmFeatures)
    pitch: PitchFeatures = field(default_factory=PitchFeatures)
    articulation: ArticulationFeatures = field(default_factory=ArticulationFeatures)

    # Token distribution (if available)
    token_distribution: dict[str, float] = field(default_factory=dict)

    # Metadata
    source_bars: int = 0
    source_events: int = 0


class FeatureExtractor:
    """Extract features from sections and MIDI data."""

    def extract_from_section(self, section: Section) -> StyleFeatures:
        """Extract all features from a section.

        Args:
            section: Section to analyze

        Returns:
            Extracted StyleFeatures
        """
        features = StyleFeatures(
            source_bars=section.bars,
            source_events=len(section.events),
        )

        # Get guitar events only (main content)
        gtr_events = [
            e for e in section.events
            if e.track.startswith("gtr_od") and e.event_type == EventType.NOTE
        ]

        if not gtr_events:
            return features

        # Deduplicate (L/R doubling)
        unique_events = self._dedupe_stereo_events(gtr_events)

        # Extract each feature category
        features.rhythm = self._extract_rhythm_features(
            unique_events, section.bars, section.steps_per_bar
        )
        features.pitch = self._extract_pitch_features(unique_events)
        features.articulation = self._extract_articulation_features(unique_events)

        return features

    def _dedupe_stereo_events(self, events: list[Event]) -> list[Event]:
        """Remove duplicate events from L/R doubling.

        Keeps only one event per (bar, step, note) combination.
        """
        seen = set()
        unique = []
        for e in events:
            key = (e.bar, e.step, e.midi_note)
            if key not in seen:
                seen.add(key)
                unique.append(e)
        return unique

    def _extract_rhythm_features(
        self,
        events: list[Event],
        bars: int,
        steps_per_bar: int,
    ) -> RhythmFeatures:
        """Extract rhythm-related features."""
        features = RhythmFeatures()

        if not events:
            return features

        total_steps = bars * steps_per_bar

        # Build step activity map
        active_steps = set()
        for e in events:
            for s in range(e.dur_steps):
                step_abs = (e.bar - 1) * steps_per_bar + e.step + s
                if step_abs < total_steps:
                    active_steps.add(step_abs)

        # Notes per bar (onset count)
        onset_steps = set((e.bar - 1) * steps_per_bar + e.step for e in events)
        features.notes_per_bar = len(onset_steps) / max(1, bars)

        # Rest ratio
        features.rest_ratio = 1.0 - (len(active_steps) / total_steps)
        features.active_step_ratio = len(active_steps) / total_steps

        # Analyze run lengths (consecutive active steps)
        runs = []
        current_run = 0
        for step in range(total_steps):
            if step in active_steps:
                current_run += 1
            else:
                if current_run > 0:
                    runs.append(current_run)
                current_run = 0
        if current_run > 0:
            runs.append(current_run)

        if runs:
            features.avg_run_length = sum(runs) / len(runs)
            features.max_run_length = max(runs)
            run_counts = Counter(runs)
            total_runs = sum(run_counts.values())
            features.run_length_distribution = {
                k: v / total_runs for k, v in run_counts.items()
            }

        # Accent analysis
        accented = [e for e in events if "accent" in e.tags]
        if accented:
            features.accent_density = len(accented) / len(events)
            # Positions within bar cycle
            positions = [e.step % steps_per_bar for e in accented]
            features.accent_positions = list(set(positions))

        # Detect grouping (simplified)
        features.detected_grouping, features.grouping_confidence = \
            self._detect_grouping(events, steps_per_bar)

        return features

    def _detect_grouping(
        self,
        events: list[Event],
        steps_per_bar: int,
    ) -> tuple[list[int], float]:
        """Detect rhythmic grouping pattern.

        Returns:
            (detected_grouping, confidence)
        """
        # Common groupings to test
        candidates = [
            [4, 4, 4, 4],
            [3, 3, 2],
            [3, 3, 3, 3, 4],
            [5, 3],
            [5, 5, 6],
            [4, 3, 3, 3, 3],
        ]

        # Count events at each step position
        step_counts = Counter(e.step for e in events)

        best_grouping = [4, 4, 4, 4]
        best_score = 0.0

        for grouping in candidates:
            cycle_len = sum(grouping)

            # Expected accent positions
            accent_pos = set()
            cumulative = 0
            for g in grouping:
                accent_pos.add(cumulative % steps_per_bar)
                cumulative += g

            # Score based on event density at expected positions
            accent_count = sum(
                step_counts.get(pos, 0)
                for pos in accent_pos
            )
            total = sum(step_counts.values())

            if total > 0:
                score = accent_count / total
                if score > best_score:
                    best_score = score
                    best_grouping = grouping

        return best_grouping, best_score

    def _extract_pitch_features(self, events: list[Event]) -> PitchFeatures:
        """Extract pitch-related features."""
        features = PitchFeatures()

        pitches = [e.midi_note for e in events if e.midi_note is not None]
        if not pitches:
            return features

        # Pitch class histogram (0-11)
        pc_counts = Counter(p % 12 for p in pitches)
        total = sum(pc_counts.values())
        features.pitch_class_histogram = {
            k: v / total for k, v in pc_counts.items()
        }

        # Interval histogram
        intervals = []
        sorted_events = sorted(events, key=lambda e: (e.bar, e.step))
        for i in range(1, len(sorted_events)):
            prev_note = sorted_events[i-1].midi_note
            curr_note = sorted_events[i].midi_note
            if prev_note is not None and curr_note is not None:
                intervals.append(curr_note - prev_note)

        if intervals:
            interval_counts = Counter(intervals)
            total_intervals = sum(interval_counts.values())
            features.interval_histogram = {
                k: v / total_intervals for k, v in interval_counts.items()
            }

            # Movement analysis
            steps = sum(1 for i in intervals if abs(i) <= 2)
            features.step_movement_ratio = steps / len(intervals)

            ascending = sum(1 for i in intervals if i > 0)
            features.ascending_ratio = ascending / len(intervals)

            repeated = sum(1 for i in intervals if i == 0)
            features.repeated_note_ratio = repeated / len(intervals)

        # Range and average
        features.pitch_range = max(pitches) - min(pitches)
        features.avg_pitch = sum(pitches) / len(pitches)
        features.pitch_centroid = features.avg_pitch

        return features

    def _extract_articulation_features(
        self,
        events: list[Event],
    ) -> ArticulationFeatures:
        """Extract articulation-related features."""
        features = ArticulationFeatures()

        if not events:
            return features

        # Duration analysis
        durations = [e.dur_steps for e in events]
        features.avg_duration = sum(durations) / len(durations)

        dur_counts = Counter(durations)
        total = sum(dur_counts.values())
        features.duration_histogram = {k: v / total for k, v in dur_counts.items()}

        # Staccato ratio (dur <= 1)
        staccato = sum(1 for d in durations if d <= 1)
        features.staccato_ratio = staccato / len(durations)

        # Velocity analysis
        velocities = [e.velocity for e in events if e.velocity is not None]
        if velocities:
            features.avg_velocity = sum(velocities) / len(velocities)
            features.velocity_range = max(velocities) - min(velocities)

            mean_v = features.avg_velocity
            variance = sum((v - mean_v) ** 2 for v in velocities) / len(velocities)
            features.dynamic_variance = variance ** 0.5

        # Tag ratios
        palm_muted = sum(1 for e in events if "muted" in e.tags)
        dead = sum(1 for e in events if "dead" in e.tags)
        accented = sum(1 for e in events if "accent" in e.tags)

        features.palm_mute_ratio = palm_muted / len(events)
        features.dead_note_ratio = dead / len(events)
        features.accent_ratio = accented / len(events)

        return features

    def compare_features(
        self,
        a: StyleFeatures,
        b: StyleFeatures,
    ) -> float:
        """Calculate similarity between two feature sets.

        Returns:
            Similarity score (0.0 to 1.0, higher = more similar)
        """
        scores = []

        # Rhythm similarity
        rhythm_sim = self._compare_rhythm(a.rhythm, b.rhythm)
        scores.append(rhythm_sim * 0.4)  # 40% weight

        # Pitch similarity
        pitch_sim = self._compare_pitch(a.pitch, b.pitch)
        scores.append(pitch_sim * 0.35)  # 35% weight

        # Articulation similarity
        artic_sim = self._compare_articulation(a.articulation, b.articulation)
        scores.append(artic_sim * 0.25)  # 25% weight

        return sum(scores)

    def _compare_rhythm(self, a: RhythmFeatures, b: RhythmFeatures) -> float:
        """Compare rhythm features."""
        scores = []

        # Notes per bar
        diff = abs(a.notes_per_bar - b.notes_per_bar)
        scores.append(max(0, 1.0 - diff / 16))

        # Rest ratio
        diff = abs(a.rest_ratio - b.rest_ratio)
        scores.append(1.0 - diff)

        # Run length
        diff = abs(a.avg_run_length - b.avg_run_length)
        scores.append(max(0, 1.0 - diff / 8))

        # Accent density
        diff = abs(a.accent_density - b.accent_density)
        scores.append(1.0 - diff)

        return sum(scores) / len(scores)

    def _compare_pitch(self, a: PitchFeatures, b: PitchFeatures) -> float:
        """Compare pitch features."""
        scores = []

        # Pitch histogram (KL divergence proxy)
        hist_sim = self._histogram_similarity(
            a.pitch_class_histogram,
            b.pitch_class_histogram
        )
        scores.append(hist_sim)

        # Interval histogram
        int_sim = self._histogram_similarity(
            a.interval_histogram,
            b.interval_histogram
        )
        scores.append(int_sim)

        # Movement ratios
        diff = abs(a.step_movement_ratio - b.step_movement_ratio)
        scores.append(1.0 - diff)

        diff = abs(a.repeated_note_ratio - b.repeated_note_ratio)
        scores.append(1.0 - diff)

        return sum(scores) / len(scores)

    def _compare_articulation(
        self,
        a: ArticulationFeatures,
        b: ArticulationFeatures,
    ) -> float:
        """Compare articulation features."""
        scores = []

        # Duration
        dur_sim = self._histogram_similarity(
            a.duration_histogram,
            b.duration_histogram
        )
        scores.append(dur_sim)

        # Staccato ratio
        diff = abs(a.staccato_ratio - b.staccato_ratio)
        scores.append(1.0 - diff)

        # Technique ratios
        diff = abs(a.palm_mute_ratio - b.palm_mute_ratio)
        scores.append(1.0 - diff)

        diff = abs(a.accent_ratio - b.accent_ratio)
        scores.append(1.0 - diff)

        return sum(scores) / len(scores)

    def _histogram_similarity(
        self,
        a: dict[int, float],
        b: dict[int, float],
    ) -> float:
        """Calculate histogram similarity using intersection."""
        if not a or not b:
            return 0.0

        all_keys = set(a.keys()) | set(b.keys())
        intersection = sum(
            min(a.get(k, 0), b.get(k, 0))
            for k in all_keys
        )

        return intersection  # Already normalized since histograms sum to 1

"""Library Pattern Mining - extract usable patterns from imported libraries.

Analyzes imported guitar and drum patterns to extract:
- Common rhythm n-grams (2-8 step sequences)
- Grouping patterns
- Density/syncopation distributions
- Token sequence fragments

These can then be used by generators to create NEW patterns
that sound like the library but are unique.
"""

from collections import Counter
from dataclasses import dataclass, field
from typing import Optional
from random import Random

from rifffoundry.utils.debug_logger import info, debug


@dataclass
class MinedRhythmData:
    """Mined rhythm data from pattern library."""

    # N-gram frequencies: tuple of (1/0 sequence) -> count
    bigrams: Counter = field(default_factory=Counter)      # 2-step
    trigrams: Counter = field(default_factory=Counter)     # 3-step
    quadgrams: Counter = field(default_factory=Counter)    # 4-step
    octgrams: Counter = field(default_factory=Counter)     # 8-step (half bar)

    # Full bar patterns (16 steps) that appear in library
    bar_patterns: Counter = field(default_factory=Counter)

    # "Interesting" bar patterns (syncopated, not all same, not empty)
    interesting_bar_patterns: Counter = field(default_factory=Counter)

    # Position probabilities: P(note at position i) for each of 16 positions
    position_probabilities: list[float] = field(default_factory=lambda: [0.0] * 16)
    position_counts: list[int] = field(default_factory=lambda: [0] * 16)
    position_totals: int = 0

    # Density distribution: notes per bar -> count
    density_distribution: Counter = field(default_factory=Counter)

    # Syncopation distribution: syncopation % -> count
    syncopation_distribution: Counter = field(default_factory=Counter)

    # Grouping patterns found: tuple of group sizes -> count
    grouping_patterns: Counter = field(default_factory=Counter)

    # Token sequences (P, F, R, etc.) n-grams
    token_bigrams: Counter = field(default_factory=Counter)
    token_trigrams: Counter = field(default_factory=Counter)

    # Markov chain: P(next | prev, position) - conditional probabilities
    # Key: (prev_steps tuple, position) -> {0: count, 1: count}
    markov_transitions: dict = field(default_factory=dict)

    # Statistics
    total_patterns_analyzed: int = 0
    total_bars_analyzed: int = 0

    def sample_ngram(self, n: int, rng: Random) -> tuple[int, ...]:
        """Sample an n-gram based on frequency distribution.

        Args:
            n: Size of n-gram (2, 3, 4, or 8)
            rng: Random generator

        Returns:
            Tuple of 0s and 1s
        """
        counter = {2: self.bigrams, 3: self.trigrams,
                   4: self.quadgrams, 8: self.octgrams}.get(n)

        if not counter:
            # Fallback: alternating pattern
            return tuple([1, 0] * (n // 2))

        # Weighted random choice
        items = list(counter.items())
        if not items:
            return tuple([1, 0] * (n // 2))

        total = sum(c for _, c in items)
        r = rng.random() * total
        cumsum = 0
        for pattern, count in items:
            cumsum += count
            if r <= cumsum:
                return pattern

        return items[-1][0]

    def sample_bar_pattern(self, rng: Random, prefer_interesting: bool = True) -> list[int]:
        """Sample a full bar pattern (16 steps) based on frequency.

        Args:
            rng: Random generator
            prefer_interesting: If True, prefer syncopated/varied patterns

        Returns:
            List of 16 0s and 1s
        """
        # Use interesting patterns if available and preferred
        source = self.interesting_bar_patterns if (prefer_interesting and self.interesting_bar_patterns) else self.bar_patterns

        if not source:
            return [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0]

        items = list(source.items())
        total = sum(c for _, c in items)
        r = rng.random() * total
        cumsum = 0
        for pattern, count in items:
            cumsum += count
            if r <= cumsum:
                return list(pattern)

        return list(items[-1][0])

    def generate_with_markov(self, rng: Random, steps: int = 16, context_size: int = 2) -> list[int]:
        """Generate a pattern using Markov chain transitions.

        Uses learned P(next | prev context, position) to generate step by step.

        Args:
            rng: Random generator
            steps: Number of steps to generate
            context_size: How many previous steps to consider

        Returns:
            List of 0s and 1s
        """
        result = []

        # Start with high probability for downbeat
        first_prob = self.position_probabilities[0] if self.position_probabilities[0] > 0 else 0.8
        result.append(1 if rng.random() < first_prob else 0)

        for i in range(1, steps):
            pos = i % 16

            # Get context (previous steps)
            context_start = max(0, len(result) - context_size)
            context = tuple(result[context_start:])

            # Look up transition probability
            key = (context, pos)
            if key in self.markov_transitions:
                counts = self.markov_transitions[key]
                total = counts.get(0, 0) + counts.get(1, 0)
                if total > 0:
                    prob_one = counts.get(1, 0) / total
                    result.append(1 if rng.random() < prob_one else 0)
                    continue

            # Fallback to position probability
            if self.position_probabilities[pos] > 0:
                result.append(1 if rng.random() < self.position_probabilities[pos] else 0)
            else:
                # Fallback: higher on downbeats
                downbeat_prob = 0.7 if pos % 4 == 0 else 0.3
                result.append(1 if rng.random() < downbeat_prob else 0)

        return result

    def sample_density(self, rng: Random) -> float:
        """Sample a note density based on distribution."""
        if not self.density_distribution:
            return 8.0

        items = list(self.density_distribution.items())
        total = sum(c for _, c in items)
        r = rng.random() * total
        cumsum = 0
        for density, count in items:
            cumsum += count
            if r <= cumsum:
                return density

        return 8.0

    def sample_grouping(self, rng: Random) -> list[int]:
        """Sample a grouping pattern based on frequency."""
        if not self.grouping_patterns:
            return [4, 4, 4, 4]

        items = list(self.grouping_patterns.items())
        total = sum(c for _, c in items)
        r = rng.random() * total
        cumsum = 0
        for grouping, count in items:
            cumsum += count
            if r <= cumsum:
                return list(grouping)

        return [4, 4, 4, 4]

    def generate_bar_from_ngrams(self, rng: Random, steps: int = 16) -> list[int]:
        """Generate a bar by chaining n-grams together.

        This creates new patterns that statistically match the library
        but are unique combinations.

        Args:
            rng: Random generator
            steps: Number of steps to generate

        Returns:
            List of 0s and 1s
        """
        result = []

        while len(result) < steps:
            remaining = steps - len(result)

            # Choose n-gram size based on remaining space
            if remaining >= 8 and rng.random() < 0.3:
                gram = self.sample_ngram(8, rng)
            elif remaining >= 4:
                gram = self.sample_ngram(4, rng)
            elif remaining >= 3:
                gram = self.sample_ngram(3, rng)
            else:
                gram = self.sample_ngram(2, rng)

            result.extend(gram[:remaining])

        return result


class LibraryMiner:
    """Mines patterns from imported libraries to extract usable data."""

    def __init__(self):
        self._guitar_data: Optional[MinedRhythmData] = None
        self._drum_data: Optional[MinedRhythmData] = None
        self._combined_data: Optional[MinedRhythmData] = None

    def mine_guitar_library(self, force: bool = False) -> MinedRhythmData:
        """Mine patterns from the guitar library.

        Args:
            force: Force re-mining even if cached

        Returns:
            MinedRhythmData with extracted patterns
        """
        if self._guitar_data and not force:
            return self._guitar_data

        from rifffoundry.patterns.library import get_guitar_library_manager

        data = MinedRhythmData()
        manager = get_guitar_library_manager()
        patterns = manager.list_patterns()

        for pattern in patterns:
            if not pattern.rhythm_grid:
                continue

            grid = pattern.rhythm_grid
            self._extract_ngrams(grid, data)
            self._extract_bar_patterns(grid, data)

            # Record density (notes per bar)
            if pattern.note_density:
                density_bucket = round(pattern.note_density)
                data.density_distribution[density_bucket] += 1

            # Record syncopation
            if pattern.syncopation_score:
                sync_bucket = round(pattern.syncopation_score * 10) / 10
                data.syncopation_distribution[sync_bucket] += 1

            # Extract grouping from pattern
            grouping = self._detect_grouping(grid)
            if grouping:
                data.grouping_patterns[tuple(grouping)] += 1

            # Token sequences
            if pattern.token_sequence:
                self._extract_token_ngrams(pattern.token_sequence, data)

            data.total_patterns_analyzed += 1
            data.total_bars_analyzed += pattern.bars

        # Compute position probabilities
        self._finalize_position_probabilities(data)

        self._guitar_data = data
        info(f"Mined guitar library: {data.total_patterns_analyzed} patterns, "
             f"{len(data.bar_patterns)} unique bar patterns, "
             f"{len(data.interesting_bar_patterns)} interesting patterns, "
             f"{len(data.grouping_patterns)} grouping types")

        return data

    def mine_drum_library(self, force: bool = False) -> MinedRhythmData:
        """Mine patterns from the drum library (kick patterns).

        Args:
            force: Force re-mining even if cached

        Returns:
            MinedRhythmData with extracted kick patterns
        """
        if self._drum_data and not force:
            return self._drum_data

        from rifffoundry.drums.library import get_drum_library_manager

        data = MinedRhythmData()
        manager = get_drum_library_manager()
        patterns = manager.list_patterns()

        for pattern in patterns:
            if not pattern.kick_grid:
                continue

            grid = pattern.kick_grid
            self._extract_ngrams(grid, data)
            self._extract_bar_patterns(grid, data)

            # Count kick density
            kicks_per_bar = sum(grid) / max(1, len(grid) // 16)
            density_bucket = round(kicks_per_bar)
            data.density_distribution[density_bucket] += 1

            data.total_patterns_analyzed += 1
            data.total_bars_analyzed += pattern.bars

        # Compute position probabilities
        self._finalize_position_probabilities(data)

        self._drum_data = data
        info(f"Mined drum library: {data.total_patterns_analyzed} patterns, "
             f"{len(data.bar_patterns)} unique bar patterns, "
             f"{len(data.interesting_bar_patterns)} interesting patterns")

        return data

    def _finalize_position_probabilities(self, data: MinedRhythmData) -> None:
        """Compute final position probabilities from counts."""
        if data.position_totals > 0:
            for i in range(16):
                data.position_probabilities[i] = data.position_counts[i] / data.position_totals

    def get_combined_data(self, force: bool = False) -> MinedRhythmData:
        """Get combined mined data from both libraries.

        Prioritizes guitar patterns but uses drum kicks as supplement.
        """
        if self._combined_data and not force:
            return self._combined_data

        gtr = self.mine_guitar_library()
        drum = self.mine_drum_library()

        # Combine with guitar taking priority
        combined = MinedRhythmData()
        combined.bigrams = gtr.bigrams + drum.bigrams
        combined.trigrams = gtr.trigrams + drum.trigrams
        combined.quadgrams = gtr.quadgrams + drum.quadgrams
        combined.octgrams = gtr.octgrams + drum.octgrams
        combined.bar_patterns = gtr.bar_patterns + drum.bar_patterns
        combined.interesting_bar_patterns = gtr.interesting_bar_patterns + drum.interesting_bar_patterns
        combined.density_distribution = gtr.density_distribution + drum.density_distribution
        combined.syncopation_distribution = gtr.syncopation_distribution
        combined.grouping_patterns = gtr.grouping_patterns
        combined.token_bigrams = gtr.token_bigrams
        combined.token_trigrams = gtr.token_trigrams
        combined.total_patterns_analyzed = gtr.total_patterns_analyzed + drum.total_patterns_analyzed
        combined.total_bars_analyzed = gtr.total_bars_analyzed + drum.total_bars_analyzed

        # Combine position probabilities (weighted average)
        combined.position_totals = gtr.position_totals + drum.position_totals
        if combined.position_totals > 0:
            for i in range(16):
                combined.position_counts[i] = gtr.position_counts[i] + drum.position_counts[i]
                combined.position_probabilities[i] = combined.position_counts[i] / combined.position_totals

        # Combine Markov transitions
        combined.markov_transitions = dict(gtr.markov_transitions)
        for key, counts in drum.markov_transitions.items():
            if key in combined.markov_transitions:
                combined.markov_transitions[key][0] += counts.get(0, 0)
                combined.markov_transitions[key][1] += counts.get(1, 0)
            else:
                combined.markov_transitions[key] = dict(counts)

        self._combined_data = combined
        return combined

    def _extract_ngrams(self, grid: list[int], data: MinedRhythmData) -> None:
        """Extract n-grams from a rhythm grid."""
        grid_len = len(grid)

        # Bigrams
        for i in range(grid_len - 1):
            gram = (grid[i], grid[i + 1])
            data.bigrams[gram] += 1

        # Trigrams
        for i in range(grid_len - 2):
            gram = (grid[i], grid[i + 1], grid[i + 2])
            data.trigrams[gram] += 1

        # Quadgrams
        for i in range(grid_len - 3):
            gram = (grid[i], grid[i + 1], grid[i + 2], grid[i + 3])
            data.quadgrams[gram] += 1

        # Octgrams (8-step, half bar)
        for i in range(grid_len - 7):
            gram = tuple(grid[i:i + 8])
            data.octgrams[gram] += 1

    def _extract_bar_patterns(self, grid: list[int], data: MinedRhythmData) -> None:
        """Extract full bar patterns (16 steps each)."""
        for i in range(0, len(grid) - 15, 16):
            bar = tuple(grid[i:i + 16])
            data.bar_patterns[bar] += 1

            # Check if "interesting" (not empty, not all same, some variety)
            if self._is_interesting_pattern(bar):
                data.interesting_bar_patterns[bar] += 1

            # Update position probabilities
            for pos, val in enumerate(bar):
                data.position_counts[pos] += val
            data.position_totals += 1

            # Update Markov transitions
            self._extract_markov_transitions(list(bar), data)

    def _is_interesting_pattern(self, bar: tuple) -> bool:
        """Check if a bar pattern is musically interesting.

        Filters out:
        - All zeros (silence)
        - All ones (constant)
        - Too sparse (< 3 notes)
        - Too dense (> 12 notes)
        """
        note_count = sum(bar)

        # Filter extremes
        if note_count < 3 or note_count > 12:
            return False

        # Check for variety (not all same value)
        if len(set(bar)) < 2:
            return False

        # Check for some syncopation (notes on off-beats)
        offbeat_notes = sum(bar[i] for i in [1, 2, 3, 5, 6, 7, 9, 10, 11, 13, 14, 15])
        if offbeat_notes < 1:
            return False  # Too straight

        return True

    def _extract_markov_transitions(self, bar: list[int], data: MinedRhythmData, context_size: int = 2) -> None:
        """Extract Markov chain transitions from a bar.

        Learns P(next | prev context, position in bar)
        """
        for i in range(1, len(bar)):
            pos = i % 16

            # Get context
            context_start = max(0, i - context_size)
            context = tuple(bar[context_start:i])

            key = (context, pos)
            if key not in data.markov_transitions:
                data.markov_transitions[key] = {0: 0, 1: 0}

            data.markov_transitions[key][bar[i]] += 1

    def _detect_grouping(self, grid: list[int]) -> list[int]:
        """Detect grouping pattern from rhythm grid.

        Looks for accent patterns (notes after rests or first notes).
        """
        if not grid or not any(grid):
            return []

        groups = []
        current_group = 0

        for i, val in enumerate(grid):
            current_group += 1
            if val == 1:
                # Check if this is an accent (after rest or start)
                is_accent = (i == 0) or (grid[i - 1] == 0)
                if is_accent and current_group > 1:
                    groups.append(current_group - 1)
                    current_group = 1

        if current_group > 0:
            groups.append(current_group)

        # Normalize: combine small groups, limit to reasonable sizes
        normalized = []
        accumulated = 0
        for g in groups:
            accumulated += g
            if accumulated >= 2:
                normalized.append(min(accumulated, 8))
                accumulated = 0

        if accumulated > 0:
            if normalized:
                normalized[-1] += accumulated
            else:
                normalized.append(accumulated)

        return normalized[:8]  # Limit to 8 groups

    def _extract_token_ngrams(self, token_seq: str, data: MinedRhythmData) -> None:
        """Extract n-grams from token sequence (P, F, R, etc.)."""
        # Remove bar separators
        tokens = token_seq.replace("|", "")

        for i in range(len(tokens) - 1):
            bigram = tokens[i:i + 2]
            data.token_bigrams[bigram] += 1

        for i in range(len(tokens) - 2):
            trigram = tokens[i:i + 3]
            data.token_trigrams[trigram] += 1


# Singleton instance
_miner: Optional[LibraryMiner] = None


def get_library_miner() -> LibraryMiner:
    """Get the singleton library miner."""
    global _miner
    if _miner is None:
        _miner = LibraryMiner()
    return _miner


def get_mined_rhythm_data() -> MinedRhythmData:
    """Convenience function to get combined mined rhythm data."""
    return get_library_miner().get_combined_data()

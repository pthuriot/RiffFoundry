"""Pattern sampler for generation.

Provides sampling utilities for using imported patterns in generation.
Allows generators to draw from the pattern library for rhythm, tokens,
and interval inspiration.
"""

from random import Random
from typing import Optional

from rifffoundry.patterns.riff_patterns import (
    RiffPattern, RiffStyle, RiffComplexity
)
from rifffoundry.patterns.library import (
    get_guitar_library_manager,
    get_bass_library_manager,
    RiffPatternLibraryManager
)
from rifffoundry.utils.debug_logger import debug


class PatternSampler:
    """Samples patterns and features from the pattern library.

    Provides various sampling strategies for generation:
    - Random pattern selection with style filtering
    - Rhythm grid sampling
    - Token sequence sampling
    - Interval distribution sampling
    - Grouping pattern sampling
    """

    def __init__(
        self,
        use_guitar: bool = True,
        use_bass: bool = True,
        blend_factor: float = 0.5
    ):
        """Initialize the sampler.

        Args:
            use_guitar: Include guitar patterns
            use_bass: Include bass patterns
            blend_factor: How much to weight library patterns (0.0-1.0)
        """
        self.use_guitar = use_guitar
        self.use_bass = use_bass
        self.blend_factor = blend_factor

        self._guitar_manager: Optional[RiffPatternLibraryManager] = None
        self._bass_manager: Optional[RiffPatternLibraryManager] = None

    @property
    def guitar_manager(self) -> Optional[RiffPatternLibraryManager]:
        """Lazy-load guitar manager."""
        if self._guitar_manager is None and self.use_guitar:
            self._guitar_manager = get_guitar_library_manager()
        return self._guitar_manager

    @property
    def bass_manager(self) -> Optional[RiffPatternLibraryManager]:
        """Lazy-load bass manager."""
        if self._bass_manager is None and self.use_bass:
            self._bass_manager = get_bass_library_manager()
        return self._bass_manager

    def has_patterns(self) -> bool:
        """Check if any patterns are available."""
        count = 0
        if self.guitar_manager:
            count += len(self.guitar_manager.list_patterns())
        if self.bass_manager:
            count += len(self.bass_manager.list_patterns())
        return count > 0

    def get_all_patterns(
        self,
        style: Optional[RiffStyle] = None,
        complexity: Optional[RiffComplexity] = None,
        tag: Optional[str] = None
    ) -> list[RiffPattern]:
        """Get all patterns matching filters.

        Args:
            style: Optional style filter
            complexity: Optional complexity filter
            tag: Optional tag filter

        Returns:
            List of matching patterns
        """
        patterns = []

        for manager in [self.guitar_manager, self.bass_manager]:
            if manager is None:
                continue

            if style:
                candidates = manager.get_patterns_by_style(style)
            elif complexity:
                candidates = manager.get_patterns_by_complexity(complexity)
            elif tag:
                candidates = manager.get_patterns_by_tag(tag)
            else:
                candidates = manager.list_patterns()

            patterns.extend(candidates)

        return patterns

    def sample_pattern(
        self,
        rng: Random,
        style: Optional[RiffStyle] = None,
        complexity: Optional[RiffComplexity] = None,
        tag: Optional[str] = None,
        min_bars: int = 1,
        max_bars: int = 8
    ) -> Optional[RiffPattern]:
        """Sample a random pattern matching criteria.

        Args:
            rng: Random generator
            style: Optional style filter
            complexity: Optional complexity filter
            tag: Optional tag filter
            min_bars: Minimum bar count
            max_bars: Maximum bar count

        Returns:
            Sampled RiffPattern or None
        """
        patterns = self.get_all_patterns(style, complexity, tag)

        # Filter by bar count
        patterns = [p for p in patterns if min_bars <= p.bars <= max_bars]

        if not patterns:
            return None

        return rng.choice(patterns)

    def sample_rhythm_grid(
        self,
        rng: Random,
        target_steps: int = 16,
        style: Optional[RiffStyle] = None
    ) -> Optional[list[int]]:
        """Sample a rhythm grid from the library.

        Args:
            rng: Random generator
            target_steps: Desired grid length
            style: Optional style filter

        Returns:
            Binary rhythm grid or None
        """
        patterns = self.get_all_patterns(style=style)
        if not patterns:
            return None

        # Filter to patterns with compatible length
        compatible = [p for p in patterns if p.rhythm_grid]

        if not compatible:
            return None

        pattern = rng.choice(compatible)

        # Extract rhythm grid, truncating or tiling to target
        grid = pattern.rhythm_grid

        if len(grid) >= target_steps:
            # Truncate
            return grid[:target_steps]
        else:
            # Tile
            result = []
            while len(result) < target_steps:
                result.extend(grid)
            return result[:target_steps]

    def sample_token_sequence(
        self,
        rng: Random,
        style: Optional[RiffStyle] = None
    ) -> Optional[str]:
        """Sample a token sequence from the library.

        Args:
            rng: Random generator
            style: Optional style filter

        Returns:
            Token sequence string or None
        """
        for manager in [self.guitar_manager, self.bass_manager]:
            if manager is None:
                continue

            if style:
                patterns = manager.get_patterns_by_style(style)
            else:
                patterns = manager.list_patterns()

            sequences = [p.token_sequence for p in patterns if p.token_sequence]

            if sequences:
                return rng.choice(sequences)

        return None

    def sample_grouping(
        self,
        rng: Random,
        style: Optional[RiffStyle] = None
    ) -> Optional[str]:
        """Sample a grouping signature from the library.

        Args:
            rng: Random generator
            style: Optional style filter

        Returns:
            Grouping string (e.g., "3-3-2") or None
        """
        patterns = self.get_all_patterns(style=style)
        groupings = [p.grouping_signature for p in patterns if p.grouping_signature]

        if not groupings:
            return None

        # Weight by frequency
        grouping_counts = {}
        for g in groupings:
            grouping_counts[g] = grouping_counts.get(g, 0) + 1

        # Convert to list with weighting
        weighted = []
        for g, count in grouping_counts.items():
            weighted.extend([g] * count)

        return rng.choice(weighted)

    def sample_interval_sequence(
        self,
        rng: Random,
        length: int = 4,
        style: Optional[RiffStyle] = None
    ) -> list[int]:
        """Sample an interval sequence from the library.

        Args:
            rng: Random generator
            length: Desired sequence length
            style: Optional style filter

        Returns:
            List of intervals (semitones)
        """
        patterns = self.get_all_patterns(style=style)

        # Collect all interval sequences
        all_intervals = []
        for p in patterns:
            if p.interval_sequence:
                all_intervals.extend(p.interval_sequence)

        if not all_intervals:
            # Fallback to common metal intervals
            return rng.choices([0, 1, 2, 3, 5, 7, -2, -5], k=length)

        # Sample with replacement
        return rng.choices(all_intervals, k=length)

    def get_style_distribution(self) -> dict[str, float]:
        """Get the distribution of styles in the library.

        Returns:
            Dict mapping style name to proportion
        """
        patterns = self.get_all_patterns()
        if not patterns:
            return {}

        counts = {}
        for p in patterns:
            style = p.detected_style.value
            counts[style] = counts.get(style, 0) + 1

        total = len(patterns)
        return {s: c / total for s, c in counts.items()}

    def get_avg_density(self, style: Optional[RiffStyle] = None) -> float:
        """Get average note density from the library.

        Args:
            style: Optional style filter

        Returns:
            Average notes per bar
        """
        patterns = self.get_all_patterns(style=style)
        if not patterns:
            return 8.0  # Default

        densities = [p.note_density for p in patterns if p.note_density > 0]
        if not densities:
            return 8.0

        return sum(densities) / len(densities)

    def get_avg_syncopation(self, style: Optional[RiffStyle] = None) -> float:
        """Get average syncopation score from the library.

        Args:
            style: Optional style filter

        Returns:
            Average syncopation (0.0 to 1.0)
        """
        patterns = self.get_all_patterns(style=style)
        if not patterns:
            return 0.3  # Default

        scores = [p.syncopation_score for p in patterns]
        return sum(scores) / len(scores)

    def blend_bit_pattern(
        self,
        generated: list[int],
        rng: Random,
        style: Optional[RiffStyle] = None
    ) -> list[int]:
        """Blend a generated pattern with a library pattern.

        Uses the sampler's blend_factor to mix.

        Args:
            generated: Generated bit pattern
            rng: Random generator
            style: Optional style filter

        Returns:
            Blended pattern
        """
        if self.blend_factor <= 0:
            return generated

        library_grid = self.sample_rhythm_grid(rng, len(generated), style)

        if library_grid is None:
            return generated

        # Blend based on blend_factor
        result = []
        for i in range(len(generated)):
            if rng.random() < self.blend_factor:
                # Use library value
                result.append(library_grid[i] if i < len(library_grid) else generated[i])
            else:
                # Use generated value
                result.append(generated[i])

        return result


# Singleton instance
_pattern_sampler: Optional[PatternSampler] = None


def get_pattern_sampler() -> PatternSampler:
    """Get the singleton pattern sampler.

    Returns:
        PatternSampler instance
    """
    global _pattern_sampler

    if _pattern_sampler is None:
        _pattern_sampler = PatternSampler()

    return _pattern_sampler


def reset_pattern_sampler() -> None:
    """Reset the singleton (for testing)."""
    global _pattern_sampler
    _pattern_sampler = None

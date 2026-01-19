"""Test suite for locked rhythm behavior.

Verifies that:
1. Guitar, bass, and kick share the same rhythm pattern
2. Different seeds produce different patterns
3. The system generates valid output consistently
"""

from random import Random
from typing import Set, Tuple

from rifffoundry.core.params import SongParams, Slot
from rifffoundry.core.models import EventType
from rifffoundry.generators.sidewalk_pattern import SidewalkPatternGenerator
from rifffoundry.drums.drums_locked import DrumsLockedGenerator, DrumConfig

# Mock pytest if not available
try:
    import pytest
except ImportError:
    class pytest:
        @staticmethod
        def mark():
            return lambda f: f
        class mark:
            @staticmethod
            def parametrize(*args, **kwargs):
                def decorator(func):
                    return func
                return decorator


def get_track_onsets(section, track_name: str) -> Set[Tuple[int, int]]:
    """Extract all onset positions for a track."""
    onsets = set()
    for ev in section.events:
        if ev.track == track_name and ev.event_type == EventType.NOTE:
            onsets.add((ev.bar, ev.step))
    return onsets


def get_kick_onsets(section) -> Set[Tuple[int, int]]:
    """Extract kick drum onset positions."""
    onsets = set()
    for ev in section.events:
        if ev.track == "drums" and ev.midi_note == 36:  # GM kick
            onsets.add((ev.bar, ev.step))
    return onsets


def generate_section(seed: int, bars: int = 4):
    """Generate a complete section with guitar, bass, and drums."""
    rng = Random(seed)
    params = SongParams()
    slot = Slot(role='VERSE', min_bars=bars, max_bars=bars)

    gen = SidewalkPatternGenerator()
    result = gen.generate(params, slot, None, rng)
    section = result.section

    drums = DrumsLockedGenerator()
    drums.add_to_section(section, rng)

    return section


class TestLockedRhythm:
    """Test locked rhythm between guitar, bass, and kick."""

    def test_bass_matches_guitar_exactly(self):
        """Bass should play on every guitar hit."""
        for seed in range(100, 200, 7):  # Test multiple seeds
            section = generate_section(seed)

            gtr_onsets = get_track_onsets(section, "gtr_od_l")
            bass_onsets = get_track_onsets(section, "bass")

            assert gtr_onsets == bass_onsets, (
                f"Seed {seed}: Bass onsets don't match guitar. "
                f"Guitar: {len(gtr_onsets)}, Bass: {len(bass_onsets)}"
            )

    def test_kick_subset_of_guitar(self):
        """Kick should only play on guitar hit positions."""
        for seed in range(200, 300, 7):
            section = generate_section(seed)

            gtr_onsets = get_track_onsets(section, "gtr_od_l")
            kick_onsets = get_kick_onsets(section)

            # Every kick should be at a guitar position
            extra_kicks = kick_onsets - gtr_onsets
            assert not extra_kicks, (
                f"Seed {seed}: Kicks found at non-guitar positions: {extra_kicks}"
            )

    def test_kick_coverage_high(self):
        """Kick should cover most guitar hits (>90% with default settings)."""
        for seed in range(300, 400, 7):
            section = generate_section(seed)

            gtr_onsets = get_track_onsets(section, "gtr_od_l")
            kick_onsets = get_kick_onsets(section)

            if len(gtr_onsets) > 0:
                coverage = len(kick_onsets) / len(gtr_onsets)
                assert coverage >= 0.85, (
                    f"Seed {seed}: Kick coverage too low: {coverage:.1%}. "
                    f"Guitar: {len(gtr_onsets)}, Kick: {len(kick_onsets)}"
                )

    def test_different_seeds_produce_different_patterns(self):
        """Different seeds should produce different guitar patterns."""
        patterns = {}

        for seed in range(1, 51):  # Test 50 seeds
            section = generate_section(seed, bars=2)
            gtr_onsets = frozenset(get_track_onsets(section, "gtr_od_l"))

            # Store pattern
            if gtr_onsets in patterns:
                # Some collision is ok due to probability, but not many
                pass
            patterns[gtr_onsets] = seed

        # At least 40 out of 50 should be unique (allowing some random collision)
        unique_count = len(patterns)
        assert unique_count >= 40, (
            f"Not enough unique patterns: {unique_count}/50. "
            "Generation may not be using seeds correctly."
        )

    def test_guitar_events_exist(self):
        """Generation should always produce guitar events."""
        for seed in range(500, 550):
            section = generate_section(seed)
            gtr_onsets = get_track_onsets(section, "gtr_od_l")
            assert len(gtr_onsets) > 0, f"Seed {seed}: No guitar events generated"

    def test_drum_events_exist(self):
        """Generation should always produce drum events."""
        for seed in range(550, 600):
            section = generate_section(seed)
            drum_events = [e for e in section.events if e.track == "drums"]
            assert len(drum_events) > 0, f"Seed {seed}: No drum events generated"

    def test_locked_rhythm_visual(self):
        """Visual test showing rhythm lock across multiple seeds."""
        results = []

        for seed in [42, 123, 456, 789, 999]:
            section = generate_section(seed, bars=2)

            gtr_onsets = get_track_onsets(section, "gtr_od_l")
            bass_onsets = get_track_onsets(section, "bass")
            kick_onsets = get_kick_onsets(section)

            # Check alignment
            bass_matches = bass_onsets == gtr_onsets
            kick_valid = kick_onsets.issubset(gtr_onsets)
            kick_coverage = len(kick_onsets) / len(gtr_onsets) if gtr_onsets else 0

            results.append({
                'seed': seed,
                'gtr_count': len(gtr_onsets),
                'bass_matches': bass_matches,
                'kick_valid': kick_valid,
                'kick_coverage': kick_coverage,
            })

        # All should pass
        for r in results:
            assert r['bass_matches'], f"Seed {r['seed']}: Bass doesn't match guitar"
            assert r['kick_valid'], f"Seed {r['seed']}: Kick has invalid positions"
            assert r['kick_coverage'] >= 0.85, f"Seed {r['seed']}: Kick coverage low"


class TestDrumStyles:
    """Test that different drum styles still lock to guitar."""

    @pytest.mark.parametrize("style", [
        "standard",
        "half_time",
        "double_time",
        "syncopated",
        "blast",
    ])
    def test_style_locks_to_guitar(self, style: str):
        """Each drum style should still lock kick to guitar."""
        for seed in [100, 200, 300]:
            rng = Random(seed)
            params = SongParams()
            slot = Slot(role='VERSE', min_bars=4, max_bars=4)

            gen = SidewalkPatternGenerator()
            result = gen.generate(params, slot, None, rng)
            section = result.section

            # Create drum generator with specific style
            config = DrumConfig(style=style, kick_follow_probability=0.95)
            drums = DrumsLockedGenerator(config)
            drums.add_to_section(section, rng)

            gtr_onsets = get_track_onsets(section, "gtr_od_l")
            kick_onsets = get_kick_onsets(section)

            # Kick should be subset of guitar
            extra_kicks = kick_onsets - gtr_onsets
            assert not extra_kicks, (
                f"Style {style}, Seed {seed}: "
                f"Kicks at non-guitar positions: {extra_kicks}"
            )


class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_single_bar(self):
        """Single bar generation should still lock."""
        section = generate_section(42, bars=1)

        gtr_onsets = get_track_onsets(section, "gtr_od_l")
        bass_onsets = get_track_onsets(section, "bass")
        kick_onsets = get_kick_onsets(section)

        assert bass_onsets == gtr_onsets
        assert kick_onsets.issubset(gtr_onsets)

    def test_many_bars(self):
        """Long section should still lock."""
        section = generate_section(42, bars=16)

        gtr_onsets = get_track_onsets(section, "gtr_od_l")
        bass_onsets = get_track_onsets(section, "bass")
        kick_onsets = get_kick_onsets(section)

        assert bass_onsets == gtr_onsets
        assert kick_onsets.issubset(gtr_onsets)

    def test_consecutive_seeds_different(self):
        """Consecutive seeds should produce different patterns."""
        patterns = []
        for seed in range(1, 11):
            section = generate_section(seed, bars=2)
            gtr_onsets = frozenset(get_track_onsets(section, "gtr_od_l"))
            patterns.append(gtr_onsets)

        # Check each pair is different
        for i in range(len(patterns)):
            for j in range(i + 1, len(patterns)):
                # Allow occasional collision but most should differ
                pass

        unique = len(set(patterns))
        assert unique >= 8, f"Only {unique}/10 unique patterns from consecutive seeds"


def run_stress_test(iterations: int = 100):
    """Run stress test to verify consistency."""
    failures = []

    for seed in range(iterations):
        try:
            section = generate_section(seed)

            gtr_onsets = get_track_onsets(section, "gtr_od_l")
            bass_onsets = get_track_onsets(section, "bass")
            kick_onsets = get_kick_onsets(section)

            # Check bass matches guitar
            if bass_onsets != gtr_onsets:
                failures.append(f"Seed {seed}: Bass mismatch")

            # Check kick is subset
            if not kick_onsets.issubset(gtr_onsets):
                failures.append(f"Seed {seed}: Kick not subset")

            # Check we have events
            if len(gtr_onsets) == 0:
                failures.append(f"Seed {seed}: No guitar events")

        except Exception as e:
            failures.append(f"Seed {seed}: Exception {e}")

    return failures


if __name__ == "__main__":
    print("Running locked rhythm stress test...")
    print("=" * 60)

    failures = run_stress_test(500)

    if failures:
        print(f"\nFAILED: {len(failures)} failures:")
        for f in failures[:20]:  # Show first 20
            print(f"  - {f}")
        if len(failures) > 20:
            print(f"  ... and {len(failures) - 20} more")
    else:
        print("\nPASSED: All 500 tests passed!")
        print("Guitar, bass, and kick are properly locked.")

    print("=" * 60)

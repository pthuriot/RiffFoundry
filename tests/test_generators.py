"""Tests for generators."""

import pytest
from random import Random

from rifffoundry.core.params import SongParams, Slot
from rifffoundry.generators.registry import GeneratorRegistry, get_default_registry
from rifffoundry.generators.sidewalk_pattern import SidewalkPatternGenerator
from rifffoundry.drums.drums_locked import DrumsLockedGenerator, DrumConfig


class TestSidewalkPatternGenerator:
    """Tests for sidewalk pattern generator."""

    def test_generate_basic(self, default_params, verse_slot, rng):
        gen = SidewalkPatternGenerator()
        result = gen.generate(default_params, verse_slot, None, rng)

        assert result is not None
        assert result.section is not None
        assert result.section.bars == 8
        assert len(result.section.events) > 0

    def test_determinism(self, default_params, verse_slot):
        gen = SidewalkPatternGenerator()

        rng1 = Random(42)
        result1 = gen.generate(default_params, verse_slot, None, rng1)

        rng2 = Random(42)
        result2 = gen.generate(default_params, verse_slot, None, rng2)

        # Same seed should produce same events
        assert len(result1.section.events) == len(result2.section.events)
        for e1, e2 in zip(result1.section.events, result2.section.events):
            assert e1.bar == e2.bar
            assert e1.step == e2.step
            assert e1.midi_note == e2.midi_note

    def test_suitable(self, default_params):
        gen = SidewalkPatternGenerator()

        verse_slot = Slot(role="VERSE")
        assert gen.suitable(default_params, verse_slot)

        breakdown_slot = Slot(role="BREAKDOWN")
        assert gen.suitable(default_params, breakdown_slot)

        intro_slot = Slot(role="INTRO")
        assert not gen.suitable(default_params, intro_slot)

    def test_has_multiple_tracks(self, default_params, verse_slot, rng):
        gen = SidewalkPatternGenerator()
        result = gen.generate(default_params, verse_slot, None, rng)

        tracks = set(e.track for e in result.section.events)
        assert "gtr_od_l" in tracks
        assert "gtr_od_r" in tracks
        assert "bass" in tracks


class TestDrumsLockedGenerator:
    """Tests for drums locked generator."""

    def test_generate_drums(self, empty_section, rng):
        # Add some guitar events first
        from rifffoundry.core.models import Event, EventType
        for bar in range(1, 5):
            for step in [0, 4, 8, 12]:
                empty_section.add_event(Event(
                    bar=bar,
                    step=step,
                    dur_steps=2,
                    track="gtr_od_l",
                    event_type=EventType.NOTE,
                    midi_note=36,
                    velocity=110 if step == 0 else 90,
                    tags={"accent"} if step == 0 else set(),
                ))

        drum_gen = DrumsLockedGenerator()
        events = drum_gen.generate(empty_section, rng)

        assert len(events) > 0

        # Should have kick, snare, and cymbals
        drums = set(e.midi_note for e in events)
        assert 36 in drums or 35 in drums  # Kick
        assert 38 in drums  # Snare

    def test_half_time_config(self, empty_section, rng):
        config = DrumConfig(half_time=True)
        drum_gen = DrumsLockedGenerator(config)

        # Add minimal guitar
        from rifffoundry.core.models import Event, EventType
        empty_section.add_event(Event(
            bar=1, step=0, dur_steps=1, track="gtr_od_l",
            event_type=EventType.NOTE, midi_note=36, tags={"accent"}
        ))

        events = drum_gen.generate(empty_section, rng)
        snare_events = [e for e in events if e.midi_note == 38]

        # In half-time, snare should be on beat 3
        for snare in snare_events:
            if "fill" not in snare.tags:
                assert snare.step == 8  # Beat 3 in 16th grid


class TestGeneratorRegistry:
    """Tests for generator registry."""

    def test_register_and_get(self):
        registry = GeneratorRegistry()
        gen = SidewalkPatternGenerator()
        registry.register(gen)

        retrieved = registry.get("GEN_SIDEWALK_PATTERN")
        assert retrieved is not None
        assert retrieved.name() == "GEN_SIDEWALK_PATTERN"

    def test_find_suitable(self, default_params):
        registry = get_default_registry()

        verse_slot = Slot(role="VERSE")
        suitable = registry.find_suitable(default_params, verse_slot)
        assert len(suitable) > 0

    def test_select(self, default_params, rng):
        registry = get_default_registry()
        verse_slot = Slot(role="VERSE")

        selected = registry.select(default_params, verse_slot, rng)
        assert selected is not None

    def test_generate(self, default_params, verse_slot, rng):
        registry = get_default_registry()
        result = registry.generate(default_params, verse_slot, None, rng)

        assert result is not None
        assert result.section is not None

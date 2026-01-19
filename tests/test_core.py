"""Tests for core models and utilities."""

import pytest
from random import Random

from rifffoundry.core.models import Event, Section, Song, Preset, EventType, SectionRole
from rifffoundry.core.grid import Grid
from rifffoundry.core.tokens import Token, TokenStream
from rifffoundry.core.params import SongParams, Slot


class TestEvent:
    """Tests for Event model."""

    def test_create_event(self):
        event = Event(
            bar=1,
            step=0,
            dur_steps=2,
            track="gtr_od_l",
            midi_note=36,
            velocity=100,
        )
        assert event.bar == 1
        assert event.step == 0
        assert event.midi_note == 36

    def test_event_tags(self):
        event = Event(
            bar=1, step=0, dur_steps=1, track="gtr_od_l",
            tags={"muted", "accent"}
        )
        assert event.is_muted
        assert event.is_accented
        assert not event.is_dead

    def test_to_absolute_step(self):
        event = Event(bar=2, step=4, dur_steps=1, track="gtr_od_l")
        assert event.to_absolute_step(16) == 20  # (2-1)*16 + 4

    def test_clone(self):
        event = Event(bar=1, step=0, dur_steps=1, track="gtr_od_l", midi_note=36)
        cloned = event.clone(bar=2, midi_note=48)
        assert cloned.bar == 2
        assert cloned.midi_note == 48
        assert cloned.track == "gtr_od_l"


class TestGrid:
    """Tests for Grid utilities."""

    def test_steps_per_bar(self):
        grid = Grid(time_sig_num=4, time_sig_den=4, steps_per_beat=4)
        assert grid.steps_per_bar == 16

    def test_bar_step_to_ticks(self):
        grid = Grid.straight_4_4()
        ticks = grid.bar_step_to_ticks(1, 0, ppq=480)
        assert ticks == 0

        ticks = grid.bar_step_to_ticks(1, 4, ppq=480)
        assert ticks == 480  # One beat

        ticks = grid.bar_step_to_ticks(2, 0, ppq=480)
        assert ticks == 1920  # One bar

    def test_quantize(self):
        grid = Grid.straight_4_4()
        quantized = grid.quantize_ticks(125, ppq=480)
        assert quantized == 120  # Nearest step

    def test_triplet_grid(self):
        grid = Grid.triplet_4_4()
        assert grid.steps_per_beat == 3
        assert grid.steps_per_bar == 12


class TestTokenStream:
    """Tests for token stream."""

    def test_from_string(self):
        stream = TokenStream.from_string("P-PF|P-PX", steps_per_bar=4)
        assert stream.bars == 2
        assert len(stream.events) == 5

    def test_to_string(self):
        stream = TokenStream(bars=1, steps_per_bar=4)
        stream.add_token(Token.PEDAL, 1, 0)
        stream.add_token(Token.FRETTED, 1, 2)
        result = stream.to_string()
        assert "P" in result
        assert "F" in result

    def test_from_bits(self):
        bits = [1, 0, 1, 1, 0, 0, 0, 1]
        stream = TokenStream.from_bits(bits, bars=1, steps_per_bar=8)
        assert stream.onset_count == 4

    def test_density(self):
        stream = TokenStream(bars=1, steps_per_bar=16)
        for i in range(0, 16, 2):
            stream.add_token(Token.PEDAL, 1, i)
        assert stream.density == 0.5


class TestSection:
    """Tests for Section model."""

    def test_create_section(self):
        section = Section(
            section_id="test",
            role=SectionRole.VERSE,
            bars=4,
        )
        assert section.bars == 4
        assert section.steps_per_bar == 16  # 4 beats * 4 steps

    def test_add_event(self):
        section = Section(section_id="test", role=SectionRole.VERSE, bars=4)
        event = Event(bar=1, step=0, dur_steps=1, track="gtr_od_l")
        section.add_event(event)
        assert len(section.events) == 1

    def test_events_for_track(self):
        section = Section(section_id="test", role=SectionRole.VERSE, bars=4)
        section.add_event(Event(bar=1, step=0, dur_steps=1, track="gtr_od_l"))
        section.add_event(Event(bar=1, step=0, dur_steps=1, track="drums"))

        gtr_events = section.events_for_track("gtr_od_l")
        assert len(gtr_events) == 1


class TestSongParams:
    """Tests for SongParams."""

    def test_randomize(self):
        params = SongParams.randomize(seed=42)
        assert 100 <= params.bpm <= 200
        assert params.seed == 42

    def test_determinism(self):
        params1 = SongParams.randomize(seed=123)
        params2 = SongParams.randomize(seed=123)
        assert params1.bpm == params2.bpm
        assert params1.tuning == params2.tuning

    def test_choose_time_signature(self):
        params = SongParams(odd_time_probability=0.0)
        rng = Random(42)
        time_sig = params.choose_time_signature(rng)
        assert time_sig == (4, 4)


class TestPreset:
    """Tests for Preset model."""

    def test_builtin_presets(self):
        presets = Preset.builtin_presets()
        assert len(presets) >= 3

        djent = Preset.djent_tension_332()
        assert djent.grouping_pattern == [3, 3, 2]
        assert 0 in djent.interval_set  # Root
        assert 6 in djent.interval_set  # Tritone

    def test_groove_halftime(self):
        preset = Preset.groove_halftime()
        assert preset.grouping_pattern == [4, 4, 4, 4]
        assert preset.accent_policy == "downbeats"

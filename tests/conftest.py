"""Pytest configuration and fixtures."""

import pytest
from random import Random

from rifffoundry.core.models import Section, SectionRole
from rifffoundry.core.params import SongParams, Slot


@pytest.fixture
def rng():
    """Seeded random generator for deterministic tests."""
    return Random(42)


@pytest.fixture
def default_params():
    """Default song parameters for testing."""
    return SongParams(
        seed=42,
        bpm=140,
        tuning=["C2", "G2", "C3", "F3", "A3", "D4"],
    )


@pytest.fixture
def verse_slot():
    """Default verse slot for testing."""
    return Slot(role="VERSE", min_bars=8, max_bars=8)


@pytest.fixture
def breakdown_slot():
    """Breakdown slot for testing."""
    return Slot(role="BREAKDOWN", min_bars=8, max_bars=8, energy_target=0.9)


@pytest.fixture
def empty_section():
    """Empty section for testing."""
    return Section(
        section_id="test_section",
        role=SectionRole.VERSE,
        bars=4,
        time_sig=(4, 4),
        steps_per_beat=4,
    )

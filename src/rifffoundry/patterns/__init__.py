"""Riff pattern analysis and library management.

This module provides tools for importing, analyzing, and managing
guitar and bass riff patterns extracted from MIDI files.
"""

from rifffoundry.patterns.riff_patterns import (
    RiffPattern,
    RiffPatternLibrary,
    RiffNote,
    InstrumentType,
    RiffStyle,
    RiffComplexity,
)
from rifffoundry.patterns.riff_importer import (
    RiffPatternImporter,
    GuitarPatternImporter,
    BassPatternImporter,
)
from rifffoundry.patterns.library import (
    RiffPatternLibraryManager,
    get_guitar_library_manager,
    get_bass_library_manager,
    get_guitar_patterns_dir,
    get_bass_patterns_dir,
)
from rifffoundry.patterns.sampler import (
    PatternSampler,
    get_pattern_sampler,
)

__all__ = [
    # Data models
    "RiffPattern",
    "RiffPatternLibrary",
    "RiffNote",
    # Enums
    "InstrumentType",
    "RiffStyle",
    "RiffComplexity",
    # Importers
    "RiffPatternImporter",
    "GuitarPatternImporter",
    "BassPatternImporter",
    # Library management
    "RiffPatternLibraryManager",
    "get_guitar_library_manager",
    "get_bass_library_manager",
    "get_guitar_patterns_dir",
    "get_bass_patterns_dir",
    # Sampling
    "PatternSampler",
    "get_pattern_sampler",
]

"""Riff pattern library management.

Handles persistence and access to guitar and bass pattern libraries.
Provides singleton managers for application-wide access.
"""

from pathlib import Path
from typing import Optional

from rifffoundry.patterns.riff_patterns import (
    RiffPattern, RiffPatternLibrary,
    InstrumentType, RiffStyle, RiffComplexity
)
from rifffoundry.patterns.riff_importer import (
    RiffPatternImporter, GuitarPatternImporter, BassPatternImporter
)
from rifffoundry.utils.paths import get_data_dir, ensure_dir
from rifffoundry.utils.debug_logger import info, warning


# Library filenames
GUITAR_LIBRARY_FILENAME = "guitar_patterns.json"
BASS_LIBRARY_FILENAME = "bass_patterns.json"

# Singleton instances
_guitar_library_manager: Optional["RiffPatternLibraryManager"] = None
_bass_library_manager: Optional["RiffPatternLibraryManager"] = None


def get_guitar_patterns_dir() -> Path:
    """Get the guitar patterns directory."""
    guitar_dir = get_data_dir() / "GuitarPatterns"
    ensure_dir(guitar_dir)
    return guitar_dir


def get_bass_patterns_dir() -> Path:
    """Get the bass patterns directory."""
    bass_dir = get_data_dir() / "BassPatterns"
    ensure_dir(bass_dir)
    return bass_dir


class RiffPatternLibraryManager:
    """Manager for riff pattern libraries.

    Handles:
    - Loading/saving the library
    - Importing new patterns
    - Querying patterns by style/complexity
    """

    def __init__(
        self,
        instrument: InstrumentType,
        library_path: Path | str | None = None
    ):
        """Initialize the library manager.

        Args:
            instrument: Guitar or bass
            library_path: Custom library path, or None for default
        """
        self.instrument = instrument

        if library_path:
            self.library_path = Path(library_path)
        elif instrument == InstrumentType.GUITAR:
            self.library_path = get_guitar_patterns_dir() / GUITAR_LIBRARY_FILENAME
        else:
            self.library_path = get_bass_patterns_dir() / BASS_LIBRARY_FILENAME

        self._library: RiffPatternLibrary | None = None

        # Use specialized importer
        if instrument == InstrumentType.GUITAR:
            self._importer = GuitarPatternImporter()
        else:
            self._importer = BassPatternImporter()

    @property
    def library(self) -> RiffPatternLibrary:
        """Get the current library, loading if needed."""
        if self._library is None:
            self._library = self._load_or_create()
        return self._library

    def _load_or_create(self) -> RiffPatternLibrary:
        """Load library from disk or create new."""
        if self.library_path.exists():
            try:
                library = RiffPatternLibrary.load(self.library_path)
                info(f"Loaded {self.instrument.value} library: {len(library.patterns)} patterns")
                return library
            except Exception as e:
                warning(f"Failed to load {self.instrument.value} library: {e}")

        # Create new empty library
        name = f"RiffFoundry {self.instrument.value.title()} Patterns"
        library = RiffPatternLibrary(name=name, instrument=self.instrument)
        info(f"Created new {self.instrument.value} pattern library")
        return library

    def save(self) -> None:
        """Save the library to disk."""
        if self._library:
            self._library.save(self.library_path)
            info(f"Saved {self.instrument.value} library: {len(self._library.patterns)} patterns")

    def reload(self) -> None:
        """Force reload from disk."""
        self._library = None
        _ = self.library  # Trigger load

    def import_file(
        self,
        path: Path | str,
        overwrite: bool = True
    ) -> list[RiffPattern]:
        """Import a MIDI or Guitar Pro file.

        Args:
            path: Path to MIDI or GP file
            overwrite: If True, replace existing patterns with same ID (default True)

        Returns:
            List of imported RiffPatterns (may be multiple from one file)
        """
        patterns = self._importer.import_file(path)
        added = []

        for pattern in patterns:
            # Check for duplicate by ID
            existing = self.library.get_pattern(pattern.pattern_id)
            if existing:
                if overwrite:
                    self.library.remove_pattern(pattern.pattern_id)
                    info(f"Replacing pattern: {pattern.name}")
                else:
                    warning(f"Pattern already exists: {pattern.pattern_id} (skipping)")
                    continue

            # Also check by source file (different segment count could change ID)
            existing_by_source = self._find_by_source(pattern.source_file, pattern.name)
            if existing_by_source:
                if overwrite:
                    self.library.remove_pattern(existing_by_source.pattern_id)
                    info(f"Replacing pattern from same source: {pattern.name}")
                else:
                    continue

            self.library.add_pattern(pattern)
            added.append(pattern)

        if added:
            self.save()

        return added

    def _find_by_source(self, source_file: str, name: str) -> Optional[RiffPattern]:
        """Find a pattern by source file and name."""
        for p in self.library.patterns:
            if p.source_file == source_file and p.name == name:
                return p
        return None

    def import_directory(
        self,
        path: Path | str,
        style_name: Optional[str] = None,
        recursive: bool = True,
        overwrite: bool = True
    ) -> list[RiffPattern]:
        """Import all MIDI and Guitar Pro files from a directory as a style.

        Args:
            path: Directory path
            style_name: Optional style name (added as tag)
            recursive: Search subfolders (default True)
            overwrite: If True, replace existing patterns (default True)

        Returns:
            List of imported patterns
        """
        temp_library = self._importer.import_directory(path, style_name, recursive=recursive)
        added = []

        for pattern in temp_library.patterns:
            # Add style tag
            if style_name:
                pattern.tags.add(style_name)

            # Check for duplicate by ID
            existing = self.library.get_pattern(pattern.pattern_id)
            if existing:
                if overwrite:
                    self.library.remove_pattern(pattern.pattern_id)
                else:
                    continue

            # Check by source file
            existing_by_source = self._find_by_source(pattern.source_file, pattern.name)
            if existing_by_source:
                if overwrite:
                    self.library.remove_pattern(existing_by_source.pattern_id)
                else:
                    continue

            self.library.add_pattern(pattern)
            added.append(pattern)

        if added:
            self.library.compute_statistics()
            self.save()

        return added

    def remove_pattern(self, pattern_id: str) -> bool:
        """Remove a pattern from the library.

        Args:
            pattern_id: Pattern ID to remove

        Returns:
            True if removed
        """
        removed = self.library.remove_pattern(pattern_id)
        if removed:
            self.library.compute_statistics()
            self.save()
        return removed

    def get_pattern(self, pattern_id: str) -> Optional[RiffPattern]:
        """Get a pattern by ID."""
        return self.library.get_pattern(pattern_id)

    def list_patterns(self) -> list[RiffPattern]:
        """List all patterns."""
        return self.library.patterns

    def get_patterns_by_style(self, style: RiffStyle) -> list[RiffPattern]:
        """Get patterns matching a style."""
        return self.library.get_patterns_by_style(style)

    def get_patterns_by_complexity(self, complexity: RiffComplexity) -> list[RiffPattern]:
        """Get patterns by complexity."""
        return self.library.get_patterns_by_complexity(complexity)

    def get_patterns_by_tag(self, tag: str) -> list[RiffPattern]:
        """Get patterns with a specific tag."""
        return [p for p in self.library.patterns if tag in p.tags]

    def get_token_sequences(self) -> list[str]:
        """Get all token sequences for sampling."""
        return self.library.get_token_sequences()

    def get_rhythm_grids(self) -> list[list[int]]:
        """Get all rhythm grids for sampling."""
        return self.library.get_rhythm_grids()

    def get_statistics(self) -> dict:
        """Get library statistics."""
        return self.library.get_statistics()

    def get_interval_histogram(self) -> dict[int, int]:
        """Get aggregate interval histogram."""
        self.library.compute_statistics()
        return self.library.interval_aggregate


def get_guitar_library_manager() -> RiffPatternLibraryManager:
    """Get the singleton guitar library manager.

    Returns:
        RiffPatternLibraryManager for guitar patterns
    """
    global _guitar_library_manager

    if _guitar_library_manager is None:
        _guitar_library_manager = RiffPatternLibraryManager(InstrumentType.GUITAR)

    return _guitar_library_manager


def get_bass_library_manager() -> RiffPatternLibraryManager:
    """Get the singleton bass library manager.

    Returns:
        RiffPatternLibraryManager for bass patterns
    """
    global _bass_library_manager

    if _bass_library_manager is None:
        _bass_library_manager = RiffPatternLibraryManager(InstrumentType.BASS)

    return _bass_library_manager


def reset_library_managers() -> None:
    """Reset singletons (for testing)."""
    global _guitar_library_manager, _bass_library_manager
    _guitar_library_manager = None
    _bass_library_manager = None

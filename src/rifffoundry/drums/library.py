"""Drum pattern library management.

Handles persistence and access to the drum pattern library.
Provides a singleton manager for application-wide access.
"""

from pathlib import Path
from typing import Optional

from rifffoundry.drums.patterns import (
    DrumPattern, DrumPatternLibrary, DrumStyle, PatternType,
)
from rifffoundry.utils.paths import get_drum_patterns_dir
from rifffoundry.utils.debug_logger import info, warning


# Default library filename
LIBRARY_FILENAME = "drum_library.json"

# Singleton instance
_library_manager: Optional["DrumPatternLibraryManager"] = None


class DrumPatternLibraryManager:
    """Manager for the drum pattern library.

    Handles:
    - Loading/saving the library
    - Importing new patterns
    - Querying patterns by style/type
    """

    def __init__(self, library_path: Path | str | None = None):
        """Initialize the library manager.

        Args:
            library_path: Custom library path, or None for default
        """
        if library_path:
            self.library_path = Path(library_path)
        else:
            self.library_path = get_drum_patterns_dir() / LIBRARY_FILENAME

        self._library: DrumPatternLibrary | None = None
        self._importer = None  # Lazy init to avoid circular import

    @property
    def importer(self):
        """Get the importer (lazy loaded)."""
        if self._importer is None:
            from rifffoundry.importers.drum_import import DrumPatternImporter
            self._importer = DrumPatternImporter()
        return self._importer

    @property
    def library(self) -> DrumPatternLibrary:
        """Get the current library, loading if needed."""
        if self._library is None:
            self._library = self._load_or_create()
        return self._library

    def _load_or_create(self) -> DrumPatternLibrary:
        """Load library from disk or create new."""
        if self.library_path.exists():
            try:
                library = DrumPatternLibrary.load(self.library_path)
                info(f"Loaded drum library: {len(library.patterns)} patterns")
                return library
            except Exception as e:
                warning(f"Failed to load drum library: {e}")

        # Create new empty library
        library = DrumPatternLibrary(name="RiffFoundry Drum Patterns")
        info("Created new drum pattern library")
        return library

    def save(self) -> None:
        """Save the library to disk."""
        if self._library:
            self._library.save(self.library_path)
            info(f"Saved drum library: {len(self._library.patterns)} patterns")

    def reload(self) -> None:
        """Force reload from disk."""
        self._library = None
        _ = self.library  # Trigger load

    def import_file(
        self,
        path: Path | str,
        overwrite: bool = True
    ) -> DrumPattern | None:
        """Import a drum pattern MIDI file.

        Args:
            path: Path to MIDI file
            overwrite: If True, replace existing patterns (default True)

        Returns:
            Imported DrumPattern or None
        """
        pattern = self.importer.import_file(path)

        if pattern:
            # Check for duplicate by ID
            existing = self.library.get_pattern(pattern.pattern_id)
            if existing:
                if overwrite:
                    self.library.remove_pattern(pattern.pattern_id)
                    info(f"Replacing drum pattern: {pattern.name}")
                else:
                    warning(f"Pattern already exists: {pattern.pattern_id} (skipping)")
                    return existing

            # Also check by source file
            existing_by_source = self._find_by_source(pattern.source_file)
            if existing_by_source:
                if overwrite:
                    self.library.remove_pattern(existing_by_source.pattern_id)
                else:
                    return existing_by_source

            self.library.add_pattern(pattern)
            self.save()

        return pattern

    def _find_by_source(self, source_file: str) -> DrumPattern | None:
        """Find a pattern by source file."""
        for p in self.library.patterns:
            if p.source_file == source_file:
                return p
        return None

    def import_directory(
        self,
        path: Path | str,
        recursive: bool = True,
        overwrite: bool = True
    ) -> list[DrumPattern]:
        """Import all MIDI files from a directory.

        Args:
            path: Path to directory
            recursive: Search subfolders (default True)
            overwrite: If True, replace existing patterns (default True)

        Returns:
            List of imported patterns
        """
        patterns = self.importer.import_directory(path, recursive=recursive)

        added = []
        for pattern in patterns:
            # Check for duplicate by ID
            existing = self.library.get_pattern(pattern.pattern_id)
            if existing:
                if overwrite:
                    self.library.remove_pattern(pattern.pattern_id)
                else:
                    continue

            # Check by source file
            existing_by_source = self._find_by_source(pattern.source_file)
            if existing_by_source:
                if overwrite:
                    self.library.remove_pattern(existing_by_source.pattern_id)
                else:
                    continue

            self.library.add_pattern(pattern)
            added.append(pattern)

        if added:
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
            self.save()
        return removed

    def get_pattern(self, pattern_id: str) -> DrumPattern | None:
        """Get a pattern by ID."""
        return self.library.get_pattern(pattern_id)

    def list_patterns(self) -> list[DrumPattern]:
        """List all patterns."""
        return self.library.patterns

    def get_grooves(self, style: DrumStyle | None = None) -> list[DrumPattern]:
        """Get groove patterns, optionally filtered by style."""
        return self.library.get_grooves(style)

    def get_fills(self) -> list[DrumPattern]:
        """Get fill patterns."""
        return self.library.get_fills()

    def get_kick_patterns(self, style: DrumStyle | None = None) -> list[list[int]]:
        """Get kick grid patterns for sampling."""
        return self.library.get_kick_patterns(style)

    def get_snare_patterns(self, style: DrumStyle | None = None) -> list[list[int]]:
        """Get snare grid patterns for sampling."""
        return self.library.get_snare_patterns(style)

    def get_hihat_patterns(self, style: DrumStyle | None = None) -> list[list[int]]:
        """Get hi-hat grid patterns for sampling."""
        return self.library.get_hihat_patterns(style)

    def get_patterns_by_time_sig(self, time_sig: tuple[int, int]) -> list[DrumPattern]:
        """Get patterns matching a time signature."""
        return self.library.get_patterns_by_time_sig(time_sig)

    def get_grooves_by_time_sig(
        self,
        time_sig: tuple[int, int],
        style: DrumStyle | None = None
    ) -> list[DrumPattern]:
        """Get groove patterns matching time signature and optional style."""
        return self.library.get_grooves_by_time_sig(time_sig, style)

    def get_statistics(self) -> dict:
        """Get library statistics."""
        return self.library.get_statistics()

    def get_patterns_by_style(self, style: DrumStyle) -> list[DrumPattern]:
        """Get patterns matching a style."""
        return self.library.get_patterns_by_style(style)

    def get_patterns_by_type(self, pattern_type: PatternType) -> list[DrumPattern]:
        """Get patterns matching a type."""
        return self.library.get_patterns_by_type(pattern_type)


def get_drum_library_manager() -> DrumPatternLibraryManager:
    """Get the singleton drum library manager.

    Returns:
        DrumPatternLibraryManager instance
    """
    global _library_manager

    if _library_manager is None:
        _library_manager = DrumPatternLibraryManager()

    return _library_manager


def reset_drum_library_manager() -> None:
    """Reset the singleton (for testing)."""
    global _library_manager
    _library_manager = None

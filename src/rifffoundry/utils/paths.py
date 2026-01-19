"""Path utilities for relative and UNC path handling.

This module ensures RiffFoundry works correctly regardless of where it's installed,
including on network drives with UNC paths (\\\\server\\share\\...).
"""

import os
import sys
from pathlib import Path
from typing import Optional


def get_project_root() -> Path:
    """Get the absolute path to the RiffFoundry project root.

    This ensures paths are always relative to the project installation,
    not the current working directory. Works with UNC paths.

    Returns:
        Absolute Path to the project root directory
    """
    # This file is at: RiffFoundry/src/rifffoundry/utils/paths.py
    # Project root is: RiffFoundry/
    this_file = Path(__file__).resolve()
    # Go up: utils -> rifffoundry -> src -> RiffFoundry
    return this_file.parent.parent.parent.parent


def get_src_root() -> Path:
    """Get the source root (src/rifffoundry) directory.

    Returns:
        Path to src/rifffoundry
    """
    return get_project_root() / "src" / "rifffoundry"


def get_data_dir() -> Path:
    """Get the data directory for user data.

    Creates the directory if it doesn't exist.

    Returns:
        Path to the data directory
    """
    data_dir = get_project_root() / "data"
    ensure_dir(data_dir)
    return data_dir


def get_presets_dir() -> Path:
    """Get the presets directory."""
    presets_dir = get_data_dir() / "Presets"
    ensure_dir(presets_dir)
    return presets_dir


def get_stylepacks_dir() -> Path:
    """Get the style packs directory."""
    stylepacks_dir = get_data_dir() / "StylePacks"
    ensure_dir(stylepacks_dir)
    return stylepacks_dir


def get_drum_patterns_dir() -> Path:
    """Get the drum patterns directory."""
    drum_dir = get_data_dir() / "DrumPatterns"
    ensure_dir(drum_dir)
    return drum_dir


def get_takes_dir() -> Path:
    """Get the takes directory."""
    takes_dir = get_data_dir() / "Takes"
    ensure_dir(takes_dir)
    return takes_dir


def get_sessions_dir() -> Path:
    """Get the sessions directory."""
    sessions_dir = get_data_dir() / "Sessions"
    ensure_dir(sessions_dir)
    return sessions_dir


def get_exports_dir() -> Path:
    """Get the exports directory."""
    exports_dir = get_data_dir() / "Exports"
    ensure_dir(exports_dir)
    return exports_dir


def get_logs_dir() -> Path:
    """Get the logs directory."""
    logs_dir = get_project_root() / "logs"
    ensure_dir(logs_dir)
    return logs_dir


def get_cache_dir() -> Path:
    """Get the cache directory."""
    cache_dir = get_project_root() / "cache"
    ensure_dir(cache_dir)
    return cache_dir


def get_config_path() -> Path:
    """Get the config file path."""
    return get_project_root() / "config.json"


def get_gui_settings_path() -> Path:
    """Get the GUI settings file path."""
    return get_project_root() / "gui_settings.json"


def ensure_dir(path: Path) -> None:
    """Ensure a directory exists, handling Windows network path quirks.

    Args:
        path: Directory path to create
    """
    try:
        if not path.exists():
            path.mkdir(parents=True, exist_ok=True)
    except FileExistsError:
        # Directory already exists - can happen with network paths on Windows
        pass
    except OSError as e:
        # Log but don't crash - the operation might still work
        print(f"Warning: Could not create directory {path}: {e}")


def normalize_path(path: str | Path) -> Path:
    """Normalize a path, handling UNC paths correctly.

    Args:
        path: Path string or Path object

    Returns:
        Normalized absolute Path
    """
    p = Path(path)

    # Use resolve() for full normalization, but handle UNC paths
    try:
        return p.resolve()
    except OSError:
        # Fallback for problematic paths
        return p.absolute()


def relative_to_project(path: str | Path) -> Path:
    """Convert a path to be relative to the project root.

    If the path is already relative, it's treated as relative to project root.
    If absolute, it's returned as-is.

    Args:
        path: Path to convert

    Returns:
        Absolute path
    """
    p = Path(path)
    if p.is_absolute():
        return normalize_path(p)
    return normalize_path(get_project_root() / p)


def is_unc_path(path: str | Path) -> bool:
    """Check if a path is a UNC path (network path).

    Args:
        path: Path to check

    Returns:
        True if UNC path (starts with \\\\ or //)
    """
    path_str = str(path)
    return path_str.startswith("\\\\") or path_str.startswith("//")


def path_exists_safe(path: Path) -> bool:
    """Check if path exists, handling network path timeouts gracefully.

    Args:
        path: Path to check

    Returns:
        True if exists, False otherwise (including on timeout/error)
    """
    try:
        return path.exists()
    except (OSError, PermissionError):
        return False


def get_default_output_dir() -> Path:
    """Get a sensible default output directory.

    Returns Exports dir in the project, or user's Documents if that fails.
    """
    try:
        exports = get_exports_dir()
        if path_exists_safe(exports) or not is_unc_path(exports):
            return exports
    except Exception:
        pass

    # Fallback to user's home directory
    return Path.home() / "RiffFoundry_Exports"


def setup_working_directory() -> None:
    """Set up the working directory for the application.

    Changes to the project root to ensure relative paths work correctly.
    """
    project_root = get_project_root()
    try:
        os.chdir(project_root)
    except OSError as e:
        print(f"Warning: Could not change to project directory: {e}")


# Module-level initialization info
def get_runtime_info() -> dict:
    """Get runtime environment information for debugging.

    Returns:
        Dict with runtime info
    """
    return {
        "python_version": sys.version,
        "platform": sys.platform,
        "project_root": str(get_project_root()),
        "data_dir": str(get_data_dir()),
        "logs_dir": str(get_logs_dir()),
        "cwd": os.getcwd(),
        "is_frozen": getattr(sys, 'frozen', False),
        "executable": sys.executable,
    }

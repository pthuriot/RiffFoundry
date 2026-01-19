"""Utility modules."""

from rifffoundry.utils.music_theory import (
    note_name_to_midi,
    midi_to_note_name,
    get_scale_intervals,
    get_scale_notes,
    interval_to_semitones,
    TUNING_PRESETS,
)
from rifffoundry.utils.seed import create_rng, random_seed
from rifffoundry.utils.paths import (
    get_project_root,
    get_data_dir,
    get_logs_dir,
    get_exports_dir,
    normalize_path,
)
from rifffoundry.utils.config import (
    get_config,
    get_gui_settings,
    get_config_manager,
    AppConfig,
    GUISettings,
)
from rifffoundry.utils.debug_logger import (
    init_debug_logger,
    get_logger,
    debug,
    info,
    warning,
    error,
    log_startup,
    log_shutdown,
    LoggedOperation,
)

__all__ = [
    # Music theory
    "note_name_to_midi",
    "midi_to_note_name",
    "get_scale_intervals",
    "get_scale_notes",
    "interval_to_semitones",
    "TUNING_PRESETS",
    # Seed
    "create_rng",
    "random_seed",
    # Paths
    "get_project_root",
    "get_data_dir",
    "get_logs_dir",
    "get_exports_dir",
    "normalize_path",
    # Config
    "get_config",
    "get_gui_settings",
    "get_config_manager",
    "AppConfig",
    "GUISettings",
    # Logging
    "init_debug_logger",
    "get_logger",
    "debug",
    "info",
    "warning",
    "error",
    "log_startup",
    "log_shutdown",
    "LoggedOperation",
]

"""Configuration management for RiffFoundry.

Handles loading, saving, and accessing configuration settings.
"""

import json
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Optional

from rifffoundry.utils.paths import (
    get_config_path,
    get_gui_settings_path,
    get_data_dir,
    get_exports_dir,
    get_logs_dir,
)


@dataclass
class DebugConfig:
    """Debug/logging configuration."""
    enabled: bool = True
    log_to_console: bool = True
    log_file: str = "logs/rifffoundry_debug.log"


@dataclass
class GenerationConfig:
    """Generation defaults."""
    default_bpm: int = 140
    default_bars: int = 4
    default_tuning: str = "Drop C"
    default_scale: str = "chromatic"
    batch_size: int = 8


@dataclass
class ExportConfig:
    """Export settings."""
    midi_ppq: int = 480
    include_drums: bool = True
    include_bass: bool = True
    auto_export_tab: bool = False
    output_dir: str = ""  # Empty = use default


@dataclass
class PlaybackConfig:
    """Playback settings."""
    midi_device: str = ""  # Empty = default/virtual
    metronome_enabled: bool = True
    count_in_bars: int = 1
    loop_enabled: bool = True


@dataclass
class AppConfig:
    """Main application configuration."""
    app_name: str = "RiffFoundry"
    version: str = "0.1.0"
    debug: DebugConfig = field(default_factory=DebugConfig)
    generation: GenerationConfig = field(default_factory=GenerationConfig)
    export: ExportConfig = field(default_factory=ExportConfig)
    playback: PlaybackConfig = field(default_factory=PlaybackConfig)

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "app_name": self.app_name,
            "version": self.version,
            "debug": asdict(self.debug),
            "generation": asdict(self.generation),
            "export": asdict(self.export),
            "playback": asdict(self.playback),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "AppConfig":
        """Create from dictionary."""
        return cls(
            app_name=data.get("app_name", "RiffFoundry"),
            version=data.get("version", "0.1.0"),
            debug=DebugConfig(**data.get("debug", {})),
            generation=GenerationConfig(**data.get("generation", {})),
            export=ExportConfig(**data.get("export", {})),
            playback=PlaybackConfig(**data.get("playback", {})),
        )


@dataclass
class GUISettings:
    """Persistent GUI state and user preferences."""
    # Window geometry
    window_x: int = 100
    window_y: int = 100
    window_width: int = 1400
    window_height: int = 900
    window_maximized: bool = False

    # Last used values
    last_bpm: int = 140
    last_bars: int = 4
    last_tuning: str = "Drop C"
    last_time_sig: str = "4/4"
    last_preset: str = "preset_djent_tension_332"
    last_role: str = "RIFF"
    last_template: str = "TPL_01"
    last_output_dir: str = ""

    # Recent files
    recent_presets: list = field(default_factory=list)
    recent_exports: list = field(default_factory=list)

    # UI preferences
    theme: str = "dark"
    show_piano_roll: bool = True
    show_tab_view: bool = True
    auto_play_on_generate: bool = True
    confirm_before_export: bool = True

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "GUISettings":
        """Create from dictionary."""
        # Handle list fields that might not exist
        data.setdefault("recent_presets", [])
        data.setdefault("recent_exports", [])
        return cls(**data)


class ConfigManager:
    """Manages application configuration and GUI settings."""

    def __init__(self):
        self._config: Optional[AppConfig] = None
        self._gui_settings: Optional[GUISettings] = None
        self._config_path = get_config_path()
        self._gui_settings_path = get_gui_settings_path()

    @property
    def config(self) -> AppConfig:
        """Get application config, loading if needed."""
        if self._config is None:
            self.load_config()
        return self._config

    @property
    def gui_settings(self) -> GUISettings:
        """Get GUI settings, loading if needed."""
        if self._gui_settings is None:
            self.load_gui_settings()
        return self._gui_settings

    def load_config(self) -> AppConfig:
        """Load configuration from file.

        Creates default config if file doesn't exist.
        """
        if self._config_path.exists():
            try:
                with open(self._config_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                self._config = AppConfig.from_dict(data)
            except (json.JSONDecodeError, KeyError) as e:
                print(f"Warning: Error loading config, using defaults: {e}")
                self._config = AppConfig()
                self.save_config()
        else:
            self._config = AppConfig()
            self.save_config()

        return self._config

    def save_config(self) -> None:
        """Save configuration to file."""
        if self._config is None:
            self._config = AppConfig()

        try:
            with open(self._config_path, 'w', encoding='utf-8') as f:
                json.dump(self._config.to_dict(), f, indent=2)
        except OSError as e:
            print(f"Warning: Could not save config: {e}")

    def load_gui_settings(self) -> GUISettings:
        """Load GUI settings from file."""
        if self._gui_settings_path.exists():
            try:
                with open(self._gui_settings_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                self._gui_settings = GUISettings.from_dict(data)
            except (json.JSONDecodeError, KeyError, TypeError) as e:
                print(f"Warning: Error loading GUI settings, using defaults: {e}")
                self._gui_settings = GUISettings()
        else:
            self._gui_settings = GUISettings()

        return self._gui_settings

    def save_gui_settings(self) -> None:
        """Save GUI settings to file."""
        if self._gui_settings is None:
            self._gui_settings = GUISettings()

        try:
            with open(self._gui_settings_path, 'w', encoding='utf-8') as f:
                json.dump(self._gui_settings.to_dict(), f, indent=2)
        except OSError as e:
            print(f"Warning: Could not save GUI settings: {e}")

    def update_gui_settings(self, **kwargs) -> None:
        """Update GUI settings with given values.

        Args:
            **kwargs: Setting name=value pairs
        """
        settings = self.gui_settings
        for key, value in kwargs.items():
            if hasattr(settings, key):
                setattr(settings, key, value)
        self.save_gui_settings()

    def add_recent_preset(self, preset_id: str, max_recent: int = 10) -> None:
        """Add a preset to recent list."""
        settings = self.gui_settings
        if preset_id in settings.recent_presets:
            settings.recent_presets.remove(preset_id)
        settings.recent_presets.insert(0, preset_id)
        settings.recent_presets = settings.recent_presets[:max_recent]
        self.save_gui_settings()

    def add_recent_export(self, export_path: str, max_recent: int = 10) -> None:
        """Add an export to recent list."""
        settings = self.gui_settings
        if export_path in settings.recent_exports:
            settings.recent_exports.remove(export_path)
        settings.recent_exports.insert(0, export_path)
        settings.recent_exports = settings.recent_exports[:max_recent]
        self.save_gui_settings()


# Global config manager instance
_config_manager: Optional[ConfigManager] = None


def get_config_manager() -> ConfigManager:
    """Get the global config manager instance."""
    global _config_manager
    if _config_manager is None:
        _config_manager = ConfigManager()
    return _config_manager


def get_config() -> AppConfig:
    """Convenience function to get app config."""
    return get_config_manager().config


def get_gui_settings() -> GUISettings:
    """Convenience function to get GUI settings."""
    return get_config_manager().gui_settings

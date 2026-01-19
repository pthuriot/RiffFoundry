"""Debug logger with persistent log file.

Provides comprehensive logging for debugging and bug hunting.
Can be enabled/disabled via config.
"""

import sys
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from rifffoundry.utils.paths import get_logs_dir, get_runtime_info


class SafeStreamHandler(logging.StreamHandler):
    """Stream handler that ignores errors when console is unavailable.

    On Windows, the console handle can become invalid, causing OSError
    when trying to flush. This handler catches and ignores those errors.
    """

    def emit(self, record):
        try:
            super().emit(record)
        except OSError:
            # Console handle invalid - ignore
            pass

    def flush(self):
        try:
            super().flush()
        except OSError:
            # Console handle invalid - ignore
            pass


# Module-level logger instance
_logger: Optional[logging.Logger] = None
_debug_enabled: bool = False
_log_file_path: Optional[Path] = None


def get_log_file_path() -> Path:
    """Get the path to the debug log file."""
    return get_logs_dir() / "rifffoundry_debug.log"


def init_debug_logger(enabled: bool = True, log_to_console: bool = True) -> logging.Logger:
    """Initialize the debug logger.

    Args:
        enabled: Whether debug logging is enabled
        log_to_console: Also print to console

    Returns:
        Configured logger
    """
    global _logger, _debug_enabled, _log_file_path

    _debug_enabled = enabled
    _logger = logging.getLogger("RiffFoundry")
    _logger.setLevel(logging.DEBUG if enabled else logging.WARNING)

    # Clear existing handlers
    _logger.handlers.clear()

    if not enabled:
        _logger.addHandler(logging.NullHandler())
        return _logger

    # File handler
    _log_file_path = get_log_file_path()
    _log_file_path.parent.mkdir(parents=True, exist_ok=True)

    file_handler = logging.FileHandler(
        _log_file_path,
        mode='a',  # Append mode to preserve logs across restarts
        encoding='utf-8'
    )
    file_handler.setLevel(logging.DEBUG)

    # Detailed format for file
    file_formatter = logging.Formatter(
        fmt="[%(asctime)s] [%(levelname)-8s] [%(module)s:%(funcName)s:%(lineno)d] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    file_handler.setFormatter(file_formatter)
    _logger.addHandler(file_handler)

    # Console handler (optional) - use SafeStreamHandler to avoid Windows console errors
    if log_to_console:
        console_handler = SafeStreamHandler(sys.stdout)
        console_handler.setLevel(logging.INFO)

        # Simpler format for console
        console_formatter = logging.Formatter(
            fmt="[%(levelname)s] %(message)s"
        )
        console_handler.setFormatter(console_formatter)
        _logger.addHandler(console_handler)

    return _logger


def get_logger() -> logging.Logger:
    """Get the debug logger, initializing if needed.

    Returns:
        Logger instance
    """
    global _logger
    if _logger is None:
        init_debug_logger(enabled=True)
    return _logger


def debug(message: str, component: str = None) -> None:
    """Log a debug message.

    Args:
        message: Message to log
        component: Optional component identifier
    """
    logger = get_logger()
    if component:
        logger.debug(f"[{component}] {message}")
    else:
        logger.debug(message)


def info(message: str, component: str = None) -> None:
    """Log an info message."""
    logger = get_logger()
    if component:
        logger.info(f"[{component}] {message}")
    else:
        logger.info(message)


def warning(message: str, component: str = None) -> None:
    """Log a warning message."""
    logger = get_logger()
    if component:
        logger.warning(f"[{component}] {message}")
    else:
        logger.warning(message)


def error(message: str, component: str = None, exc_info: bool = False) -> None:
    """Log an error message.

    Args:
        message: Error message
        component: Optional component identifier
        exc_info: Include exception traceback
    """
    logger = get_logger()
    if component:
        logger.error(f"[{component}] {message}", exc_info=exc_info)
    else:
        logger.error(message, exc_info=exc_info)


def exception(message: str, component: str = None) -> None:
    """Log an exception with traceback."""
    logger = get_logger()
    if component:
        logger.exception(f"[{component}] {message}")
    else:
        logger.exception(message)


def debug_separator(title: str = None) -> None:
    """Log a separator line for readability.

    Args:
        title: Optional section title
    """
    logger = get_logger()
    if title:
        logger.debug("=" * 70)
        logger.debug(f"  {title}")
        logger.debug("=" * 70)
    else:
        logger.debug("-" * 70)


def debug_dict(data: dict, title: str = None, component: str = None) -> None:
    """Log a dictionary's contents.

    Args:
        data: Dictionary to log
        title: Optional title
        component: Optional component identifier
    """
    logger = get_logger()
    prefix = f"[{component}] " if component else ""

    if title:
        logger.debug(f"{prefix}{title}:")

    for key, value in data.items():
        # Truncate long values
        value_str = str(value)
        if len(value_str) > 200:
            value_str = value_str[:200] + "..."
        logger.debug(f"{prefix}  {key}: {value_str}")


def log_startup() -> None:
    """Log application startup with system info."""
    logger = get_logger()

    logger.info("=" * 70)
    logger.info("RIFFFOUNDRY DEBUG LOG")
    logger.info(f"Started at: {datetime.now().isoformat()}")
    logger.info("=" * 70)

    runtime_info = get_runtime_info()
    for key, value in runtime_info.items():
        logger.info(f"  {key}: {value}")

    logger.info("-" * 70)


def log_shutdown() -> None:
    """Log application shutdown."""
    logger = get_logger()
    logger.info("-" * 70)
    logger.info(f"RIFFFOUNDRY SHUTDOWN at {datetime.now().isoformat()}")
    logger.info("=" * 70)


class LoggedOperation:
    """Context manager for logging operations with timing.

    Usage:
        with LoggedOperation("Generating riff"):
            # ... operation code ...
    """

    def __init__(self, operation_name: str, component: str = None):
        self.operation_name = operation_name
        self.component = component
        self.start_time: datetime = None

    def __enter__(self):
        self.start_time = datetime.now()
        prefix = f"[{self.component}] " if self.component else ""
        get_logger().info(f"{prefix}START: {self.operation_name}")
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        duration = (datetime.now() - self.start_time).total_seconds() * 1000
        prefix = f"[{self.component}] " if self.component else ""

        if exc_type is not None:
            get_logger().error(
                f"{prefix}FAILED: {self.operation_name} after {duration:.1f}ms - {exc_val}",
                exc_info=True
            )
        else:
            get_logger().info(f"{prefix}DONE: {self.operation_name} ({duration:.1f}ms)")

        return False  # Don't suppress exceptions


def log_generation(
    seed: int,
    generator: str,
    params: dict,
    result_bars: int = None,
    result_events: int = None,
) -> None:
    """Log a generation operation.

    Args:
        seed: Generation seed
        generator: Generator name
        params: Generation parameters
        result_bars: Number of bars generated
        result_events: Number of events generated
    """
    logger = get_logger()
    logger.info(f"[Generation] seed={seed}, generator={generator}")
    logger.debug(f"[Generation] params: {params}")
    if result_bars is not None:
        logger.info(f"[Generation] result: {result_bars} bars, {result_events} events")


def log_export(
    format: str,
    output_path: str,
    success: bool,
    details: str = None,
) -> None:
    """Log an export operation.

    Args:
        format: Export format (midi, tab, etc.)
        output_path: Output file path
        success: Whether export succeeded
        details: Additional details
    """
    logger = get_logger()
    status = "SUCCESS" if success else "FAILED"
    logger.info(f"[Export] {format} -> {output_path} [{status}]")
    if details:
        logger.debug(f"[Export] {details}")

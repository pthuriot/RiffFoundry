"""RiffFoundry GUI Application entry point."""

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont

from rifffoundry.utils.paths import setup_working_directory, get_project_root
from rifffoundry.utils.config import get_config, get_config_manager
from rifffoundry.utils.debug_logger import init_debug_logger, log_startup, log_shutdown, info


def main():
    """Main entry point for the GUI application."""
    # Set up working directory
    setup_working_directory()

    # Load config
    config = get_config()

    # Initialize debug logger
    init_debug_logger(
        enabled=config.debug.enabled,
        log_to_console=config.debug.log_to_console
    )
    log_startup()

    info("Starting RiffFoundry GUI...")

    # Create Qt application
    app = QApplication(sys.argv)
    app.setApplicationName("RiffFoundry")
    app.setOrganizationName("RiffFoundry")
    app.setApplicationVersion("0.1.0")

    # Set application-wide font
    font = QFont("Segoe UI", 10)
    app.setFont(font)

    # Apply dark theme
    app.setStyle("Fusion")
    from rifffoundry.ui.themes.dark import apply_dark_theme
    apply_dark_theme(app)

    # Create and show main window
    from rifffoundry.ui.main_window import MainWindow
    window = MainWindow()
    window.show()

    info("GUI initialized successfully")

    # Run event loop
    exit_code = app.exec()

    # Cleanup
    log_shutdown()

    # Save settings
    get_config_manager().save_gui_settings()

    sys.exit(exit_code)


if __name__ == "__main__":
    main()

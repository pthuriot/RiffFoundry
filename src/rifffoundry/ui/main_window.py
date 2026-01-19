"""Main application window."""

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QStackedWidget, QToolBar, QStatusBar, QLabel,
    QPushButton, QSplitter, QFrame, QMessageBox
)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QAction, QKeySequence, QIcon

from rifffoundry import __version__
from rifffoundry.utils.config import get_gui_settings, get_config_manager
from rifffoundry.utils.debug_logger import info, debug


class MainWindow(QMainWindow):
    """Main application window with screen navigation.

    Layout:
    +------------------------------------------+
    | Menu Bar                                 |
    +------------------------------------------+
    | Toolbar: [Generator] [Library] [Presets] |
    +------------------------------------------+
    |                                          |
    |           Screen Content                 |
    |                                          |
    +------------------------------------------+
    | Status Bar                               |
    +------------------------------------------+
    """

    # Signals
    screen_changed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowTitle(f"RiffFoundry v{__version__}")
        self._load_geometry()

        self._setup_ui()
        self._setup_menu()
        self._setup_toolbar()
        self._setup_statusbar()
        self._connect_signals()

        # Start on generator screen
        self._show_screen("generator")

        info("Main window initialized")

    def _load_geometry(self):
        """Load window geometry from settings."""
        settings = get_gui_settings()
        self.setGeometry(
            settings.window_x,
            settings.window_y,
            settings.window_width,
            settings.window_height
        )
        if settings.window_maximized:
            self.showMaximized()

    def _save_geometry(self):
        """Save window geometry to settings."""
        settings = get_gui_settings()
        if not self.isMaximized():
            geo = self.geometry()
            settings.window_x = geo.x()
            settings.window_y = geo.y()
            settings.window_width = geo.width()
            settings.window_height = geo.height()
        settings.window_maximized = self.isMaximized()
        get_config_manager().save_gui_settings()

    def _setup_ui(self):
        """Setup main UI structure."""
        # Central widget with stacked screens
        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.stack = QStackedWidget()

        # Create screens (lazy load imports to avoid circular deps)
        from rifffoundry.ui.screens.generator import GeneratorScreen
        from rifffoundry.ui.screens.library import LibraryScreen
        from rifffoundry.ui.screens.presets import PresetsScreen
        from rifffoundry.ui.screens.stylepacks import StylePacksScreen
        from rifffoundry.ui.screens.drum_patterns import DrumPatternsScreen
        from rifffoundry.ui.screens.guitar_patterns import GuitarPatternsScreen
        from rifffoundry.ui.screens.bass_patterns import BassPatternsScreen
        from rifffoundry.ui.screens.song_builder import SongBuilderScreen

        self.generator_screen = GeneratorScreen(self)
        self.library_screen = LibraryScreen(self)
        self.presets_screen = PresetsScreen(self)
        self.stylepacks_screen = StylePacksScreen(self)
        self.drum_patterns_screen = DrumPatternsScreen(self)
        self.guitar_patterns_screen = GuitarPatternsScreen(self)
        self.bass_patterns_screen = BassPatternsScreen(self)
        self.song_builder_screen = SongBuilderScreen(self)

        self.stack.addWidget(self.generator_screen)
        self.stack.addWidget(self.library_screen)
        self.stack.addWidget(self.presets_screen)
        self.stack.addWidget(self.stylepacks_screen)
        self.stack.addWidget(self.drum_patterns_screen)
        self.stack.addWidget(self.guitar_patterns_screen)
        self.stack.addWidget(self.bass_patterns_screen)
        self.stack.addWidget(self.song_builder_screen)

        layout.addWidget(self.stack)

        self.setCentralWidget(central)

        # Screen map for navigation
        self._screens = {
            "generator": self.generator_screen,
            "library": self.library_screen,
            "presets": self.presets_screen,
            "stylepacks": self.stylepacks_screen,
            "drum_patterns": self.drum_patterns_screen,
            "guitar_patterns": self.guitar_patterns_screen,
            "bass_patterns": self.bass_patterns_screen,
            "song_builder": self.song_builder_screen,
        }

    def _setup_menu(self):
        """Setup menu bar."""
        menubar = self.menuBar()

        # File menu
        file_menu = menubar.addMenu("&File")

        new_action = QAction("&New Session", self)
        new_action.setShortcut(QKeySequence.StandardKey.New)
        new_action.triggered.connect(self._on_new_session)
        file_menu.addAction(new_action)

        file_menu.addSeparator()

        export_action = QAction("&Export MIDI...", self)
        export_action.setShortcut(QKeySequence("Ctrl+E"))
        export_action.triggered.connect(self._on_export)
        file_menu.addAction(export_action)

        file_menu.addSeparator()

        exit_action = QAction("E&xit", self)
        exit_action.setShortcut(QKeySequence.StandardKey.Quit)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        # View menu
        view_menu = menubar.addMenu("&View")

        generator_action = QAction("&Generator", self)
        generator_action.setShortcut(QKeySequence("Ctrl+1"))
        generator_action.triggered.connect(lambda: self._show_screen("generator"))
        view_menu.addAction(generator_action)

        library_action = QAction("&Library", self)
        library_action.setShortcut(QKeySequence("Ctrl+2"))
        library_action.triggered.connect(lambda: self._show_screen("library"))
        view_menu.addAction(library_action)

        presets_action = QAction("&Presets", self)
        presets_action.setShortcut(QKeySequence("Ctrl+3"))
        presets_action.triggered.connect(lambda: self._show_screen("presets"))
        view_menu.addAction(presets_action)

        stylepacks_action = QAction("St&ylePacks", self)
        stylepacks_action.setShortcut(QKeySequence("Ctrl+4"))
        stylepacks_action.triggered.connect(lambda: self._show_screen("stylepacks"))
        view_menu.addAction(stylepacks_action)

        drums_action = QAction("&Drum Patterns", self)
        drums_action.setShortcut(QKeySequence("Ctrl+5"))
        drums_action.triggered.connect(lambda: self._show_screen("drum_patterns"))
        view_menu.addAction(drums_action)

        guitar_action = QAction("&Guitar Patterns", self)
        guitar_action.setShortcut(QKeySequence("Ctrl+6"))
        guitar_action.triggered.connect(lambda: self._show_screen("guitar_patterns"))
        view_menu.addAction(guitar_action)

        bass_action = QAction("&Bass Patterns", self)
        bass_action.setShortcut(QKeySequence("Ctrl+7"))
        bass_action.triggered.connect(lambda: self._show_screen("bass_patterns"))
        view_menu.addAction(bass_action)

        song_action = QAction("&Song Builder", self)
        song_action.setShortcut(QKeySequence("Ctrl+8"))
        song_action.triggered.connect(lambda: self._show_screen("song_builder"))
        view_menu.addAction(song_action)

        # Help menu
        help_menu = menubar.addMenu("&Help")

        about_action = QAction("&About", self)
        about_action.triggered.connect(self._on_about)
        help_menu.addAction(about_action)

        debug_action = QAction("&View Debug Log", self)
        debug_action.triggered.connect(self._on_view_log)
        help_menu.addAction(debug_action)

    def _setup_toolbar(self):
        """Setup navigation toolbar."""
        toolbar = QToolBar("Navigation")
        toolbar.setMovable(False)
        toolbar.setIconSize(QSize(24, 24))
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, toolbar)

        # Navigation buttons
        self.btn_generator = QPushButton("Generator")
        self.btn_generator.setCheckable(True)
        self.btn_generator.setChecked(True)
        self.btn_generator.clicked.connect(lambda: self._show_screen("generator"))
        toolbar.addWidget(self.btn_generator)

        self.btn_library = QPushButton("Library")
        self.btn_library.setCheckable(True)
        self.btn_library.clicked.connect(lambda: self._show_screen("library"))
        toolbar.addWidget(self.btn_library)

        self.btn_presets = QPushButton("Presets")
        self.btn_presets.setCheckable(True)
        self.btn_presets.clicked.connect(lambda: self._show_screen("presets"))
        toolbar.addWidget(self.btn_presets)

        self.btn_stylepacks = QPushButton("StylePacks")
        self.btn_stylepacks.setCheckable(True)
        self.btn_stylepacks.clicked.connect(lambda: self._show_screen("stylepacks"))
        toolbar.addWidget(self.btn_stylepacks)

        self.btn_drums = QPushButton("Drums")
        self.btn_drums.setCheckable(True)
        self.btn_drums.clicked.connect(lambda: self._show_screen("drum_patterns"))
        toolbar.addWidget(self.btn_drums)

        self.btn_guitar = QPushButton("Guitar")
        self.btn_guitar.setCheckable(True)
        self.btn_guitar.clicked.connect(lambda: self._show_screen("guitar_patterns"))
        toolbar.addWidget(self.btn_guitar)

        self.btn_bass = QPushButton("Bass")
        self.btn_bass.setCheckable(True)
        self.btn_bass.clicked.connect(lambda: self._show_screen("bass_patterns"))
        toolbar.addWidget(self.btn_bass)

        self.btn_song = QPushButton("Song Builder")
        self.btn_song.setCheckable(True)
        self.btn_song.clicked.connect(lambda: self._show_screen("song_builder"))
        toolbar.addWidget(self.btn_song)

        toolbar.addSeparator()

        # Spacer
        spacer = QWidget()
        spacer.setSizePolicy(spacer.sizePolicy().horizontalPolicy(), spacer.sizePolicy().verticalPolicy())
        spacer.setMinimumWidth(20)
        toolbar.addWidget(spacer)

        self._nav_buttons = {
            "generator": self.btn_generator,
            "library": self.btn_library,
            "presets": self.btn_presets,
            "stylepacks": self.btn_stylepacks,
            "drum_patterns": self.btn_drums,
            "guitar_patterns": self.btn_guitar,
            "bass_patterns": self.btn_bass,
            "song_builder": self.btn_song,
        }

    def _setup_statusbar(self):
        """Setup status bar."""
        self.statusbar = QStatusBar()
        self.setStatusBar(self.statusbar)

        # Permanent widgets
        self.status_seed = QLabel("Seed: --")
        self.statusbar.addPermanentWidget(self.status_seed)

        self.status_bpm = QLabel("BPM: 140")
        self.statusbar.addPermanentWidget(self.status_bpm)

        self.statusbar.showMessage("Ready")

    def _connect_signals(self):
        """Connect signals between components."""
        # Connect screen signals to main window
        self.generator_screen.status_message.connect(self.statusbar.showMessage)
        self.generator_screen.seed_changed.connect(
            lambda s: self.status_seed.setText(f"Seed: {s}")
        )
        self.generator_screen.bpm_changed.connect(
            lambda b: self.status_bpm.setText(f"BPM: {b}")
        )

    def _show_screen(self, screen_name: str):
        """Navigate to a screen.

        Args:
            screen_name: Screen identifier
        """
        if screen_name not in self._screens:
            return

        # Update button states
        for name, btn in self._nav_buttons.items():
            btn.setChecked(name == screen_name)

        # Switch screen
        self.stack.setCurrentWidget(self._screens[screen_name])
        self.screen_changed.emit(screen_name)

        debug(f"Switched to screen: {screen_name}")

    def _on_new_session(self):
        """Handle new session action."""
        self.generator_screen.new_session()
        self._show_screen("generator")

    def _on_export(self):
        """Handle export action."""
        self.generator_screen.export_current()

    def _on_about(self):
        """Show about dialog."""
        QMessageBox.about(
            self,
            "About RiffFoundry",
            f"<h2>RiffFoundry v{__version__}</h2>"
            "<p>Procedural riff and song generation for modern metal/djent.</p>"
            "<p><i>\"Kill writer's block: generate lots of riff ideas quickly.\"</i></p>"
            "<p>Built with Python, PySide6, and mido.</p>"
        )

    def _on_view_log(self):
        """Open debug log file."""
        import subprocess
        import sys
        from rifffoundry.utils.paths import get_logs_dir

        log_file = get_logs_dir() / "rifffoundry_debug.log"
        if log_file.exists():
            if sys.platform == "win32":
                subprocess.run(["notepad", str(log_file)])
            elif sys.platform == "darwin":
                subprocess.run(["open", str(log_file)])
            else:
                subprocess.run(["xdg-open", str(log_file)])
        else:
            QMessageBox.information(
                self,
                "Debug Log",
                "No debug log file found yet.\nGenerate some riffs first!"
            )

    def closeEvent(self, event):
        """Handle window close."""
        self._save_geometry()
        info("Main window closing")
        event.accept()

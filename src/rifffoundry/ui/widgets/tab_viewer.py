"""Scrolling tab viewer widget with playhead tracking.

Displays guitar tablature that scrolls during MIDI playback,
providing visual feedback synchronized with audio.
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QScrollArea, QLabel,
    QFrame, QSizePolicy
)
from PySide6.QtCore import Qt, Signal, QTimer, QRect
from PySide6.QtGui import QPainter, QColor, QFont, QPen, QFontMetrics

from rifffoundry.core.models import Section, Event, EventType
from rifffoundry.core.params import TUNING_PRESETS
from rifffoundry.playback import get_player, PlayerState
from rifffoundry.utils.debug_logger import debug


class TabCanvas(QWidget):
    """Canvas widget that renders the tablature."""

    # Visual constants - bar-based layout
    STRING_SPACING = 20
    BAR_WIDTH = 400  # Fixed width per bar (measure)
    LEFT_MARGIN = 60
    TOP_MARGIN = 30
    BAR_LINE_WIDTH = 2

    def __init__(self, parent=None):
        super().__init__(parent)

        self._section: Section | None = None
        self._tuning: list[str] = TUNING_PRESETS["Drop C"]
        self._num_strings = 6
        self._steps_per_bar = 16
        self._total_steps = 0

        # Playhead position (in steps)
        self._playhead_step = 0
        self._show_playhead = True

        # Tab data: dict of (bar, step) -> list of (string_idx, fret, tags)
        self._tab_data: dict[tuple[int, int], list[tuple[int, int, set]]] = {}

        # Active (highlighted) notes: set of (bar, step) positions currently playing
        self._active_notes: set[tuple[int, int]] = {}

        # Styling
        self._bg_color = QColor(30, 30, 35)
        self._string_color = QColor(80, 80, 90)
        self._text_color = QColor(200, 200, 210)
        self._bar_color = QColor(100, 100, 110)
        self._playhead_color = QColor(255, 100, 100, 180)
        self._accent_color = QColor(255, 180, 50)
        self._muted_color = QColor(120, 120, 130)
        self._active_color = QColor(100, 255, 100)  # Bright green for active notes

        self._font = QFont("Consolas", 10)
        self._font.setBold(True)

        self.setMinimumHeight(self._calculate_height())
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def _calculate_height(self) -> int:
        """Calculate required widget height."""
        return self.TOP_MARGIN + (self._num_strings + 1) * self.STRING_SPACING + 20

    def _calculate_width(self) -> int:
        """Calculate required widget width based on bar count."""
        num_bars = self._total_steps // self._steps_per_bar if self._steps_per_bar > 0 else 1
        return self.LEFT_MARGIN + num_bars * self.BAR_WIDTH + 40

    def _cell_width(self) -> float:
        """Get the width of one step cell within a bar."""
        return self.BAR_WIDTH / self._steps_per_bar if self._steps_per_bar > 0 else 20

    def _step_x(self, bar: int, step: int) -> int:
        """Get X coordinate for a note at given bar and step.

        Notes are centered within their step cell.
        """
        cell_w = self._cell_width()
        # Bar is 1-based, step is 0-based within bar
        bar_start_x = self.LEFT_MARGIN + (bar - 1) * self.BAR_WIDTH
        # Center note in its cell
        return int(bar_start_x + step * cell_w + cell_w / 2)

    def set_section(self, section: Section, tuning: list[str] | None = None) -> None:
        """Load a section for display.

        Args:
            section: Section to display
            tuning: Guitar tuning (note names)
        """
        self._section = section
        if tuning:
            self._tuning = tuning
        self._num_strings = len(self._tuning)
        self._steps_per_bar = section.steps_per_bar
        self._total_steps = section.total_steps

        # Build tab data from events
        self._build_tab_data()

        # Resize canvas
        self.setMinimumWidth(self._calculate_width())
        self.setMinimumHeight(self._calculate_height())
        self.update()

    def _build_tab_data(self) -> None:
        """Build tab data from section events."""
        self._tab_data.clear()

        if not self._section:
            return

        # Get guitar events - only show LEFT guitar track
        # gtr_od_r is just a stereo duplicate, not a separate part
        gtr_events = []
        for e in self._section.events:
            # Only show left guitar track (right is stereo duplicate)
            if e.track != "gtr_od_l":
                continue
            # Must be a NOTE event (same as player)
            if e.event_type != EventType.NOTE:
                continue
            # Must have valid MIDI note (same as player)
            if e.midi_note is None:
                continue
            # Skip if explicitly marked as rest or silent
            if "rest" in e.tags or "silent" in e.tags:
                continue
            # Skip dead notes - they don't produce MIDI sound (shown as 'x' in traditional tab)
            # If you want to show dead notes visually, remove this check
            if "dead" in e.tags:
                continue
            gtr_events.append(e)

        # Dedupe by position and string to prevent stacking
        # Key: (bar, step, string_idx) -> only keep first note per string per position
        seen_positions = set()

        for event in gtr_events:
            # Convert MIDI note to string/fret
            string_idx, fret = self._midi_to_tab(event.midi_note)

            if string_idx < 0:
                continue

            # Dedupe: only one note per string per position
            pos_string_key = (event.bar, event.step, string_idx)
            if pos_string_key in seen_positions:
                continue
            seen_positions.add(pos_string_key)

            pos_key = (event.bar, event.step)
            if pos_key not in self._tab_data:
                self._tab_data[pos_key] = []

            # Store string, fret, and tags for styling
            self._tab_data[pos_key].append((string_idx, fret, event.tags))

    def _midi_to_tab(self, midi_note: int) -> tuple[int, int]:
        """Convert MIDI note to string index and fret.

        Returns:
            (string_index, fret) or (-1, -1) if not playable
        """
        from rifffoundry.utils.music_theory import note_name_to_midi

        # Try each string from lowest to highest
        for string_idx in range(len(self._tuning)):
            open_note = note_name_to_midi(self._tuning[string_idx])
            fret = midi_note - open_note

            if 0 <= fret <= 24:
                return (string_idx, fret)

        return (-1, -1)

    def set_playhead(self, step: int) -> None:
        """Set playhead position.

        Args:
            step: Absolute step position
        """
        self._playhead_step = step
        self.update()

    def set_playhead_visible(self, visible: bool) -> None:
        """Show/hide playhead."""
        self._show_playhead = visible
        self.update()

    def set_active_notes(self, positions: set[tuple[int, int]]) -> None:
        """Set which notes are currently active (being played).

        Args:
            positions: Set of (bar, step) positions that are active
        """
        self._active_notes = positions
        self.update()

    def clear_active_notes(self) -> None:
        """Clear all active note highlighting."""
        self._active_notes = set()
        self.update()

    def get_playhead_x(self) -> int:
        """Get X coordinate of playhead for scrolling."""
        # Calculate bar and step from absolute step
        bar = self._playhead_step // self._steps_per_bar + 1
        step = self._playhead_step % self._steps_per_bar
        return self._step_x(bar, step)

    def paintEvent(self, event):
        """Render the tablature."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setFont(self._font)

        # Background
        painter.fillRect(self.rect(), self._bg_color)

        if not self._section:
            painter.setPen(self._text_color)
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "No section loaded")
            return

        # Draw string lines
        self._draw_strings(painter)

        # Draw bar lines
        self._draw_bar_lines(painter)

        # Draw string labels (tuning)
        self._draw_string_labels(painter)

        # Draw fret numbers
        self._draw_fret_numbers(painter)

        # Draw playhead
        if self._show_playhead:
            self._draw_playhead(painter)

        painter.end()

    def _string_y(self, string_idx: int) -> int:
        """Get Y coordinate for a string index.

        String 0 (lowest pitched) is at the bottom, highest at top.
        This matches standard tablature notation.
        """
        # Flip: lowest string (index 0) at bottom, highest at top
        flipped_idx = self._num_strings - 1 - string_idx
        return self.TOP_MARGIN + flipped_idx * self.STRING_SPACING

    def _draw_strings(self, painter: QPainter) -> None:
        """Draw horizontal string lines."""
        painter.setPen(QPen(self._string_color, 1))

        num_bars = self._section.bars if self._section else 1
        total_width = num_bars * self.BAR_WIDTH

        for i in range(self._num_strings):
            y = self._string_y(i)
            painter.drawLine(
                self.LEFT_MARGIN, y,
                self.LEFT_MARGIN + total_width, y
            )

    def _draw_bar_lines(self, painter: QPainter) -> None:
        """Draw vertical bar lines."""
        painter.setPen(QPen(self._bar_color, self.BAR_LINE_WIDTH))

        num_bars = self._section.bars if self._section else 1

        for bar in range(num_bars + 1):
            x = self.LEFT_MARGIN + bar * self.BAR_WIDTH
            y_top = self.TOP_MARGIN
            y_bottom = self.TOP_MARGIN + (self._num_strings - 1) * self.STRING_SPACING

            painter.drawLine(x, y_top, x, y_bottom)

            # Bar number
            if bar < num_bars:
                painter.setPen(self._text_color)
                painter.drawText(x + 4, self.TOP_MARGIN - 8, str(bar + 1))
                painter.setPen(QPen(self._bar_color, self.BAR_LINE_WIDTH))

    def _draw_string_labels(self, painter: QPainter) -> None:
        """Draw tuning labels on left side."""
        painter.setPen(self._text_color)

        for i in range(self._num_strings):
            y = self._string_y(i) + 4
            # Show just the note name without octave
            note = self._tuning[i][0] if self._tuning[i] else str(i + 1)
            painter.drawText(10, y, note)

    def _draw_fret_numbers(self, painter: QPainter) -> None:
        """Draw fret numbers at note positions."""
        fm = QFontMetrics(self._font)

        for (bar, step), notes in self._tab_data.items():
            # Use bar-based cell positioning
            x = self._step_x(bar, step)

            # Check if this position is active (being played)
            is_active = (bar, step) in self._active_notes

            for string_idx, fret, tags in notes:
                y = self._string_y(string_idx)

                # Draw fret number (or 'x' for dead notes)
                if "dead" in tags:
                    text = "x"
                else:
                    text = str(fret)

                text_width = fm.horizontalAdvance(text)
                text_height = fm.height()
                text_x = x - text_width // 2
                text_y = y + 5

                # Draw background rectangle for readability
                padding = 2
                if is_active:
                    # Highlight background for active notes
                    painter.fillRect(
                        text_x - padding - 1,
                        text_y - text_height + 1,
                        text_width + padding * 2 + 2,
                        text_height + 2,
                        QColor(50, 100, 50)  # Dark green background
                    )
                else:
                    painter.fillRect(
                        text_x - padding,
                        text_y - text_height + 2,
                        text_width + padding * 2,
                        text_height,
                        self._bg_color
                    )

                # Choose color based on active state or tags
                if is_active:
                    painter.setPen(self._active_color)
                elif "accent" in tags:
                    painter.setPen(self._accent_color)
                elif "muted" in tags or "dead" in tags:
                    painter.setPen(self._muted_color)
                else:
                    painter.setPen(self._text_color)

                painter.drawText(text_x, text_y, text)

    def _draw_playhead(self, painter: QPainter) -> None:
        """Draw the playhead indicator."""
        # Use bar-based positioning
        bar = self._playhead_step // self._steps_per_bar + 1
        step = self._playhead_step % self._steps_per_bar
        x = self._step_x(bar, step)
        y_top = self.TOP_MARGIN - 10
        y_bottom = self.TOP_MARGIN + (self._num_strings - 1) * self.STRING_SPACING + 10

        # Semi-transparent playhead line
        painter.setPen(QPen(self._playhead_color, 3))
        painter.drawLine(x, y_top, x, y_bottom)

        # Playhead triangle at top
        painter.setBrush(self._playhead_color)
        points = [
            (x - 6, y_top - 8),
            (x + 6, y_top - 8),
            (x, y_top),
        ]
        from PySide6.QtGui import QPolygon
        from PySide6.QtCore import QPoint
        triangle = QPolygon([QPoint(p[0], p[1]) for p in points])
        painter.drawPolygon(triangle)


class TabViewerWidget(QWidget):
    """Scrolling tab viewer with playhead tracking.

    Displays guitar tablature synchronized with MIDI playback.
    Auto-scrolls to keep the playhead visible.
    """

    def __init__(self, parent=None):
        super().__init__(parent)

        self._player = get_player()
        self._section: Section | None = None
        self._steps_per_bar = 16
        self._last_player_state = PlayerState.STOPPED

        self._setup_ui()

        # Update timer for smooth playhead movement - polls player state
        self._update_timer = QTimer(self)
        self._update_timer.timeout.connect(self._update_playhead)
        self._update_timer.setInterval(33)  # ~30 FPS
        self._update_timer.start()  # Always running, checks player state each tick

    def _setup_ui(self):
        """Setup the widget UI."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # Header
        header = QHBoxLayout()
        self._title_label = QLabel("Tab Viewer")
        self._title_label.setStyleSheet("font-weight: bold; color: #ccc;")
        header.addWidget(self._title_label)

        header.addStretch()

        # Color legend
        legend = QLabel(
            '<span style="color: #c8c8d2;">Normal</span> · '
            '<span style="color: #ffb432;">Accent</span> · '
            '<span style="color: #787882;">Muted</span>'
        )
        legend.setStyleSheet("color: #888; font-size: 10px;")
        legend.setToolTip(
            "Note colors:\n"
            "• White: Normal notes\n"
            "• Yellow: Accented notes (emphasized)\n"
            "• Gray: Palm-muted or dead notes"
        )
        header.addWidget(legend)

        header.addSpacing(20)

        self._position_label = QLabel("Bar 1")
        self._position_label.setStyleSheet("color: #888;")
        header.addWidget(self._position_label)

        layout.addLayout(header)

        # Scroll area containing the tab canvas
        self._scroll_area = QScrollArea()
        self._scroll_area.setWidgetResizable(True)
        self._scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll_area.setStyleSheet("background-color: #1e1e23;")

        # Tab canvas
        self._canvas = TabCanvas()
        self._scroll_area.setWidget(self._canvas)

        layout.addWidget(self._scroll_area)

        self.setMinimumHeight(200)

    def set_section(self, section: Section, tuning: list[str] | None = None) -> None:
        """Load a section for display.

        Args:
            section: Section to display
            tuning: Guitar tuning
        """
        self._section = section
        self._steps_per_bar = section.steps_per_bar
        self._canvas.set_section(section, tuning)
        self._title_label.setText(f"Tab Viewer - {section.role.value} ({section.bars} bars)")
        self._position_label.setText("Bar 1")

        # Reset scroll position
        self._scroll_area.horizontalScrollBar().setValue(0)

    def clear(self) -> None:
        """Clear the tab display."""
        self._section = None
        self._canvas.set_playhead(0)
        self._title_label.setText("Tab Viewer")
        self._position_label.setText("")

    def set_playhead_position(self, bar: int, step: int) -> None:
        """Set playhead position (called from external callbacks).

        This is called from player position callbacks to update
        the playhead without polling the player.

        Args:
            bar: Current bar (1-based, relative to section start)
            step: Current step within bar (0-based)
        """
        if not self._section:
            return

        # Convert bar/step to absolute step for section
        # Note: bar is 1-based, step is 0-based within bar
        absolute_step = (bar - 1) * self._steps_per_bar + step

        # Update canvas
        self._canvas.set_playhead(absolute_step)
        self._canvas.set_playhead_visible(True)

        # Highlight notes at current position
        self._canvas.set_active_notes({(bar, step)})

        # Auto-scroll to keep playhead visible
        self._scroll_to_playhead()

        # Update position label
        self._position_label.setText(f"Bar {bar}.{step + 1}")

    def _update_playhead(self) -> None:
        """Update playhead position from player (called by timer)."""
        current_state = self._player.state

        # Handle state transitions
        if current_state != self._last_player_state:
            if current_state == PlayerState.PLAYING:
                self._canvas.set_playhead_visible(True)
            elif current_state == PlayerState.STOPPED:
                self._canvas.set_playhead(0)
                self._canvas.set_playhead_visible(False)
                self._canvas.clear_active_notes()  # Clear note highlighting
                self._scroll_area.horizontalScrollBar().setValue(0)
            elif current_state == PlayerState.PAUSED:
                self._canvas.clear_active_notes()  # Clear note highlighting when paused
            self._last_player_state = current_state

        # Only update playhead position when playing
        if current_state != PlayerState.PLAYING:
            return

        if not self._section:
            return

        # Calculate current step from player position
        bpm = self._player.bpm
        position_ms = self._player._position_ms

        beat_duration_ms = 60000.0 / bpm
        step_duration_ms = beat_duration_ms / (self._steps_per_bar / 4)

        current_step = int(position_ms / step_duration_ms)

        # Calculate bar and step
        bar = current_step // self._steps_per_bar + 1
        step_in_bar = current_step % self._steps_per_bar

        # Update canvas
        self._canvas.set_playhead(current_step)

        # Update active notes at current position
        self._canvas.set_active_notes({(bar, step_in_bar)})

        # Auto-scroll to keep playhead visible
        self._scroll_to_playhead()

        # Update position label
        self._position_label.setText(f"Bar {bar}.{step_in_bar + 1}")

    def _scroll_to_playhead(self) -> None:
        """Scroll to keep playhead visible."""
        playhead_x = self._canvas.get_playhead_x()
        scroll_bar = self._scroll_area.horizontalScrollBar()

        viewport_width = self._scroll_area.viewport().width()
        current_scroll = scroll_bar.value()

        # Keep playhead in the middle-right of the viewport
        target_scroll = playhead_x - viewport_width // 3

        # Smooth scrolling
        if target_scroll > current_scroll:
            new_scroll = min(target_scroll, current_scroll + 10)
            scroll_bar.setValue(max(0, new_scroll))

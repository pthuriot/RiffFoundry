"""ASCII tablature export."""

from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from rifffoundry.core.models import Event, Section, EventType
from rifffoundry.utils.music_theory import tuning_to_midi, find_fret_position


@dataclass
class TabExportConfig:
    """Configuration for tab export.

    Attributes:
        chars_per_step: Characters per grid step
        bar_separator: Character for bar lines
        sustain_char: Character for sustained notes
        rest_char: Character for rests
        dead_char: Character for dead notes
        show_bar_numbers: Include bar numbers
        show_beat_markers: Show beat position markers
    """

    chars_per_step: int = 1
    bar_separator: str = "|"
    sustain_char: str = "-"
    rest_char: str = "-"
    dead_char: str = "x"
    show_bar_numbers: bool = True
    show_beat_markers: bool = False


class TabExporter:
    """Export sections to ASCII tablature."""

    def __init__(self, config: TabExportConfig | None = None):
        """Initialize exporter.

        Args:
            config: Export configuration
        """
        self.config = config or TabExportConfig()

    def export_section(
        self,
        section: Section,
        tuning: Sequence[str],
        track_name: str = "gtr_od_l",
        out_path: str | Path | None = None,
    ) -> str:
        """Export a section to ASCII tab.

        Args:
            section: Section to export
            tuning: Guitar tuning (e.g., ["C2", "G2", "C3", "F3", "A3", "D4"])
            track_name: Track to export
            out_path: Optional output file path

        Returns:
            ASCII tablature string
        """
        tuning_midi = tuning_to_midi(tuning)
        num_strings = len(tuning)
        steps_per_bar = section.steps_per_bar

        # Filter events for this track
        events = [e for e in section.events if e.track == track_name]

        # Build grid: [bar][string][step] = character
        grid: list[list[list[str]]] = []
        for _ in range(section.bars):
            bar_grid = [
                [self.config.rest_char for _ in range(steps_per_bar)]
                for _ in range(num_strings)
            ]
            grid.append(bar_grid)

        # Place events on grid
        for event in events:
            if event.event_type != EventType.NOTE or event.midi_note is None:
                continue

            bar_idx = event.bar - 1
            if bar_idx < 0 or bar_idx >= section.bars:
                continue

            # Find fret position
            position = find_fret_position(event.midi_note, tuning_midi)
            if position is None:
                continue

            string, fret = position
            string_idx = num_strings - string  # Reverse for tab (high string at top)

            if 0 <= string_idx < num_strings and 0 <= event.step < steps_per_bar:
                # Format fret number
                if "dead" in event.tags:
                    char = self.config.dead_char
                else:
                    char = str(fret) if fret < 10 else f"({fret})"

                grid[bar_idx][string_idx][event.step] = char

                # Add sustain characters
                if event.dur_steps > 1 and "dead" not in event.tags:
                    for s in range(1, event.dur_steps):
                        step = event.step + s
                        if step < steps_per_bar:
                            grid[bar_idx][string_idx][step] = self.config.sustain_char

        # Build output string
        lines = []

        # Header
        lines.append(f"# Section: {section.role.value} ({section.section_id})")
        lines.append(f"# Time: {section.time_sig[0]}/{section.time_sig[1]}")
        lines.append(f"# Bars: {section.bars}")
        lines.append("")

        # String labels (reversed for tab - high string at top)
        string_labels = list(reversed(tuning))

        # Process in groups of bars that fit on one line (typically 4)
        bars_per_line = 4
        for line_start in range(0, section.bars, bars_per_line):
            line_end = min(line_start + bars_per_line, section.bars)

            # Bar number header if enabled
            if self.config.show_bar_numbers:
                header = "   "  # Space for string label
                for bar_idx in range(line_start, line_end):
                    bar_width = steps_per_bar * self.config.chars_per_step + 1
                    header += f"{bar_idx + 1:<{bar_width}}"
                lines.append(header)

            # Each string
            for string_idx in range(num_strings):
                label = f"{string_labels[string_idx]:>2} "
                line = label + self.config.bar_separator

                for bar_idx in range(line_start, line_end):
                    for step in range(steps_per_bar):
                        char = grid[bar_idx][string_idx][step]
                        line += char
                    line += self.config.bar_separator

                lines.append(line)

            lines.append("")  # Blank line between groups

        result = "\n".join(lines)

        if out_path:
            Path(out_path).write_text(result)

        return result

    def export_song_tabs(
        self,
        song: "Song",
        track_name: str = "gtr_od_l",
        out_dir: str | Path | None = None,
    ) -> dict[str, str]:
        """Export tabs for all sections in a song.

        Args:
            song: Song to export
            track_name: Track to export
            out_dir: Optional output directory

        Returns:
            Dict of section_id -> tab string
        """
        tabs = {}
        out_path = Path(out_dir) if out_dir else None

        for section in song.sections:
            tab = self.export_section(section, song.tuning, track_name)
            tabs[section.section_id] = tab

            if out_path:
                out_path.mkdir(parents=True, exist_ok=True)
                section_file = out_path / f"{section.section_id}_{section.role.value}.txt"
                section_file.write_text(tab)

        return tabs


def export_section_to_ascii_tab(
    section: Section,
    tuning: Sequence[str],
    out_path: str | Path,
    track_name: str = "gtr_od_l",
) -> None:
    """Convenience function to export section tab.

    Args:
        section: Section to export
        tuning: Guitar tuning
        out_path: Output file path
        track_name: Track to export
    """
    exporter = TabExporter()
    exporter.export_section(section, tuning, track_name, out_path)

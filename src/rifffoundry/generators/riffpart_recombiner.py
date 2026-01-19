"""RiffPart Bag Recombiner Generator - Polyrhythmic part shuffling.

Creates riffs by generating a "bag" of short rhythmic/melodic cells
and recombining them in different orders and overlays to create
polyrhythmic complexity.

Technique:
1. Generate 3-5 short "cells" (1-2 beat fragments)
2. Assign cells to different metrical positions
3. Allow cells to overlap or interleave
4. Create variation by shuffling cell order
"""

from random import Random
from typing import Any
from dataclasses import dataclass

from rifffoundry.core.models import Event, Section, SectionRole, EventType
from rifffoundry.core.params import SongParams, Slot
from rifffoundry.core.tokens import Token
from rifffoundry.generators.base import SectionGenerator, GeneratorResult
from rifffoundry.utils.music_theory import note_name_to_midi, build_note_pool


@dataclass
class RiffCell:
    """A short rhythmic/melodic cell."""
    name: str
    steps: int  # Duration in steps
    pattern: list[tuple[int, int, int]]  # (offset, note_offset, velocity)
    tags: set[str]


class RiffPartRecombinerGenerator(SectionGenerator):
    """Generate riffs by recombining rhythmic cells.

    Creates polyrhythmic textures by:
    - Generating a bag of short cells
    - Distributing cells across the section
    - Allowing overlap for polyrhythmic effect
    - Varying cell selection and ordering
    """

    # Cell templates (offset, note_offset_from_root, velocity)
    CELL_TEMPLATES = {
        "chug2": RiffCell("chug2", 2, [(0, 0, 100), (1, 0, 90)], {"chug"}),
        "chug3": RiffCell("chug3", 3, [(0, 0, 110), (1, 0, 85), (2, 0, 85)], {"chug"}),
        "accent_gap": RiffCell("accent_gap", 4, [(0, 0, 120)], {"accent", "sparse"}),
        "triplet": RiffCell("triplet", 3, [(0, 0, 100), (1, 0, 95), (2, 0, 90)], {"triplet"}),
        "synco": RiffCell("synco", 4, [(0, 0, 110), (3, 0, 100)], {"syncopation"}),
        "gallop": RiffCell("gallop", 4, [(0, 0, 115), (2, 0, 85), (3, 0, 90)], {"gallop"}),
        "double": RiffCell("double", 2, [(0, 0, 110), (1, 0, 105)], {"double"}),
        "melodic_up": RiffCell("melodic_up", 4, [(0, 0, 100), (2, 3, 95), (3, 5, 90)], {"melodic"}),
        "melodic_down": RiffCell("melodic_down", 4, [(0, 7, 100), (2, 3, 95), (3, 0, 110)], {"melodic"}),
        "stop_hit": RiffCell("stop_hit", 4, [(0, 0, 127)], {"stop", "impact"}),
        "dead_notes": RiffCell("dead_notes", 3, [(0, -1, 80), (1, -1, 75), (2, -1, 70)], {"dead"}),
    }

    def name(self) -> str:
        return "GEN_RIFFPART_BAG_RECOMBINER"

    def tags(self) -> set[str]:
        return {"riff", "polyrhythm", "recombine", "variation", "complex"}

    def suitable(self, params: SongParams, slot: Slot) -> bool:
        """Suitable for complex riff sections."""
        role = slot.role
        return role in (
            "RIFF", "VERSE", "BREAKDOWN", "BRIDGE",
            "VARIATION", "DEVELOPMENT"
        )

    def weight(self, params: SongParams, slot: Slot) -> float:
        """Higher weight for variation/development slots."""
        role = slot.role
        if role in ("VARIATION", "DEVELOPMENT"):
            return 2.0
        if role in ("BRIDGE",):
            return 1.5
        return 1.0

    def generate(
        self,
        params: SongParams,
        slot: Slot,
        style_pack: Any | None,
        rng: Random,
    ) -> GeneratorResult:
        """Generate a riff using cell recombination.

        Args:
            params: Song parameters
            slot: Slot configuration
            style_pack: Optional style pack
            rng: Seeded random generator

        Returns:
            GeneratorResult with recombined riff
        """
        bars = slot.choose_bars(rng)
        section = self._create_section(slot, params, bars, rng)

        # Build note pool
        root_midi = note_name_to_midi(params.tuning[0])
        note_pool = build_note_pool(
            root_midi=root_midi,
            intervals=params.scale_intervals[:5],
            octave_range=1,
        )

        # Select cells for this riff
        num_cells = rng.randint(3, 5)
        selected_cells = self._select_cells(num_cells, rng)

        # Determine recombination strategy
        strategy = rng.choice(["sequential", "interleave", "overlay", "shuffle"])

        # Generate events using strategy
        self._apply_strategy(
            section=section,
            cells=selected_cells,
            strategy=strategy,
            root_midi=root_midi,
            note_pool=note_pool,
            rng=rng,
        )

        # Add bass support
        self._add_bass_track(section, root_midi)

        trace = {
            "generator": self.name(),
            "strategy": strategy,
            "cells": [c.name for c in selected_cells],
            "bars": bars,
        }
        section.trace.update(trace)

        return GeneratorResult(
            section=section,
            trace=trace,
            score=1.0,
        )

    def _select_cells(self, count: int, rng: Random) -> list[RiffCell]:
        """Select a diverse set of cells."""
        available = list(self.CELL_TEMPLATES.values())

        # Ensure variety - don't pick too similar cells
        selected = []
        used_tags = set()

        while len(selected) < count and available:
            cell = rng.choice(available)
            available.remove(cell)

            # Check for tag diversity (allow some overlap)
            overlap = len(cell.tags & used_tags)
            if overlap <= 1 or len(selected) < 2:
                selected.append(cell)
                used_tags.update(cell.tags)

        return selected

    def _apply_strategy(
        self,
        section: Section,
        cells: list[RiffCell],
        strategy: str,
        root_midi: int,
        note_pool: list[int],
        rng: Random,
    ) -> None:
        """Apply recombination strategy."""
        if strategy == "sequential":
            self._strategy_sequential(section, cells, root_midi, note_pool, rng)
        elif strategy == "interleave":
            self._strategy_interleave(section, cells, root_midi, note_pool, rng)
        elif strategy == "overlay":
            self._strategy_overlay(section, cells, root_midi, note_pool, rng)
        elif strategy == "shuffle":
            self._strategy_shuffle(section, cells, root_midi, note_pool, rng)

    def _strategy_sequential(
        self,
        section: Section,
        cells: list[RiffCell],
        root_midi: int,
        note_pool: list[int],
        rng: Random,
    ) -> None:
        """Place cells sequentially WITH GAPS for breathing room.

        Target: ~7-8 notes/bar based on real pattern data.
        """
        total_steps = section.total_steps
        step = 0
        cell_idx = 0

        while step < total_steps:
            cell = cells[cell_idx % len(cells)]
            self._place_cell(section, cell, step, root_midi, note_pool, rng)

            # Add gap after cell (1-4 steps of rest for breathing room)
            gap = rng.randint(1, 4)
            step += cell.steps + gap
            cell_idx += 1

    def _strategy_interleave(
        self,
        section: Section,
        cells: list[RiffCell],
        root_midi: int,
        note_pool: list[int],
        rng: Random,
    ) -> None:
        """Interleave cells at different metric positions WITH GAPS."""
        total_steps = section.total_steps
        steps_per_bar = section.steps_per_bar

        # Assign cells to beat positions (only use 2-3 per bar for proper density)
        positions = [0, 8]  # Reduced from [0, 4, 8, 12]

        for bar in range(1, section.bars + 1):
            bar_start = (bar - 1) * steps_per_bar

            # Only place 1-2 cells per bar
            cells_this_bar = rng.sample(cells, min(2, len(cells)))
            for i, cell in enumerate(cells_this_bar):
                if i < len(positions):
                    step = bar_start + positions[i]
                    if step < total_steps:
                        self._place_cell(section, cell, step, root_midi, note_pool, rng)

    def _strategy_overlay(
        self,
        section: Section,
        cells: list[RiffCell],
        root_midi: int,
        note_pool: list[int],
        rng: Random,
    ) -> None:
        """Overlay cells SPARSELY for polyrhythmic effect.

        Target: ~7-8 notes/bar based on real pattern data.
        """
        total_steps = section.total_steps

        # Primary cell every 2 beats (not every beat!)
        primary = cells[0]
        step = 0
        while step < total_steps:
            self._place_cell(section, primary, step, root_midi, note_pool, rng)
            step += 8  # Half-bar spacing instead of quarter note

        # Secondary cell with low probability
        if len(cells) > 1:
            secondary = cells[1]
            step = 4  # Offset from primary
            while step < total_steps:
                if rng.random() < 0.4:  # Reduced from 0.7
                    self._place_cell(section, secondary, step, root_midi, note_pool, rng)
                step += 8 + rng.randint(0, 4)

    def _strategy_shuffle(
        self,
        section: Section,
        cells: list[RiffCell],
        root_midi: int,
        note_pool: list[int],
        rng: Random,
    ) -> None:
        """Randomly shuffle cell order each bar WITH GAPS.

        Target: ~7-8 notes/bar based on real pattern data.
        """
        total_steps = section.total_steps
        steps_per_bar = section.steps_per_bar

        for bar in range(1, section.bars + 1):
            bar_start = (bar - 1) * steps_per_bar

            # Only use 2-3 cells per bar (not all cells)
            bar_cells = rng.sample(cells, min(2, len(cells)))
            rng.shuffle(bar_cells)

            step = bar_start
            for cell in bar_cells:
                if step >= bar_start + steps_per_bar:
                    break
                if step < total_steps:
                    self._place_cell(section, cell, step, root_midi, note_pool, rng)
                # Add gap after each cell
                gap = rng.randint(2, 5)
                step += cell.steps + gap

    def _place_cell(
        self,
        section: Section,
        cell: RiffCell,
        start_step: int,
        root_midi: int,
        note_pool: list[int],
        rng: Random,
    ) -> None:
        """Place a cell's events into the section."""
        steps_per_bar = section.steps_per_bar

        for offset, note_offset, velocity in cell.pattern:
            step_abs = start_step + offset

            if step_abs >= section.total_steps:
                continue

            bar = step_abs // steps_per_bar + 1
            step = step_abs % steps_per_bar

            # Determine MIDI note
            if note_offset == -1:
                # Dead note
                midi_note = root_midi
                tags = {"dead"}
            elif note_offset == 0:
                midi_note = root_midi
                tags = {"muted"} if "chug" in cell.tags else set()
            else:
                # Melodic note from pool
                pool_idx = note_offset % len(note_pool)
                midi_note = note_pool[pool_idx] if note_pool else root_midi
                tags = set()

            # Add accent tag for high velocity
            if velocity >= 110:
                tags.add("accent")

            tags.update(cell.tags)

            # Velocity variation
            vel = velocity + rng.randint(-5, 5)
            vel = max(60, min(127, vel))

            event_l = Event(
                bar=bar,
                step=step,
                dur_steps=1,
                track="gtr_od_l",
                event_type=EventType.NOTE,
                midi_note=midi_note,
                velocity=vel,
                channel=0,
                tags=tags,
            )
            section.add_event(event_l)
            section.add_event(event_l.clone(track="gtr_od_r", channel=1))

    def _add_bass_track(self, section: Section, root_note: int) -> None:
        """Add bass track following guitar rhythm EXACTLY.

        Bass plays on EVERY guitar hit - this is the core "locked" behavior.
        """
        gtr_events = [e for e in section.events if e.track == "gtr_od_l"]

        for gtr_event in gtr_events:
            bass_event = Event(
                bar=gtr_event.bar,
                step=gtr_event.step,
                dur_steps=gtr_event.dur_steps,
                track="bass",
                event_type=EventType.NOTE,
                midi_note=root_note,
                velocity=gtr_event.velocity,
                channel=2,
                tags=gtr_event.tags.copy(),
            )
            section.add_event(bass_event)

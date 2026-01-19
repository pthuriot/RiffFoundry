"""Transition Connector Generator - Creates transitions between sections.

Generates short transition passages that connect different song sections,
providing smooth musical bridges between contrasting parts.

Transition types:
- Build-up (energy rise)
- Breakdown (energy drop)
- Stutter stop
- Slide transition
- Drum fill bridge
- Motif echo
"""

from random import Random
from typing import Any

from rifffoundry.core.models import Event, Section, SectionRole, EventType
from rifffoundry.core.params import SongParams, Slot
from rifffoundry.generators.base import SectionGenerator, GeneratorResult
from rifffoundry.utils.music_theory import note_name_to_midi, build_note_pool


class TransitionConnectorGenerator(SectionGenerator):
    """Generate transition passages between sections.

    Creates 1-2 bar transitions with various musical gestures
    designed to connect sections smoothly.
    """

    TRANSITION_TYPES = [
        "buildup",      # Rising energy, increasing density
        "breakdown",    # Dropping energy, sparse hits
        "stutter",      # Syncopated stops and starts
        "slide",        # Pitch slides between sections
        "fill",         # Drum-focused fill bridge
        "echo",         # Motif echo/fadeout
        "impact",       # Single heavy impact
        "roll",         # Snare/tom roll transition
    ]

    def name(self) -> str:
        return "GEN_TRANSITION_CONNECTOR"

    def tags(self) -> set[str]:
        return {"transition", "connector", "bridge", "fill"}

    def suitable(self, params: SongParams, slot: Slot) -> bool:
        """Suitable for transition slots or very short sections."""
        role = slot.role.upper()
        if "TRANSITION" in role or "CONNECTOR" in role or "FILL" in role:
            return True
        # Also for very short slots
        return slot.min_bars <= 2

    def weight(self, params: SongParams, slot: Slot) -> float:
        """High weight for explicit transition slots."""
        role = slot.role.upper()
        if "TRANSITION" in role:
            return 3.0
        if "CONNECTOR" in role or "FILL" in role:
            return 2.5
        return 0.5

    def generate(
        self,
        params: SongParams,
        slot: Slot,
        style_pack: Any | None,
        rng: Random,
    ) -> GeneratorResult:
        """Generate a transition section.

        Args:
            params: Song parameters
            slot: Slot configuration
            style_pack: Optional style pack
            rng: Seeded random generator

        Returns:
            GeneratorResult with transition section
        """
        # Transitions are short
        bars = min(2, slot.choose_bars(rng))
        section = self._create_section(slot, params, bars, rng)

        # Choose transition type
        trans_type = rng.choice(self.TRANSITION_TYPES)

        # Build note pool
        root_midi = note_name_to_midi(params.tuning[0])
        note_pool = build_note_pool(
            root_midi=root_midi,
            intervals=params.scale_intervals[:4],
            octave_range=1,
        )

        # Generate based on type
        self._generate_transition(
            section=section,
            trans_type=trans_type,
            root_midi=root_midi,
            note_pool=note_pool,
            rng=rng,
        )

        # Add bass track following guitar rhythm EXACTLY
        self._add_bass_track(section, root_midi)

        trace = {
            "generator": self.name(),
            "transition_type": trans_type,
            "bars": bars,
        }
        section.trace.update(trace)

        return GeneratorResult(
            section=section,
            trace=trace,
            score=1.0,
        )

    def _generate_transition(
        self,
        section: Section,
        trans_type: str,
        root_midi: int,
        note_pool: list[int],
        rng: Random,
    ) -> None:
        """Generate transition events."""
        if trans_type == "buildup":
            self._trans_buildup(section, root_midi, rng)
        elif trans_type == "breakdown":
            self._trans_breakdown(section, root_midi, note_pool, rng)
        elif trans_type == "stutter":
            self._trans_stutter(section, root_midi, rng)
        elif trans_type == "slide":
            self._trans_slide(section, root_midi, note_pool, rng)
        elif trans_type == "fill":
            self._trans_fill(section, rng)
        elif trans_type == "echo":
            self._trans_echo(section, root_midi, note_pool, rng)
        elif trans_type == "impact":
            self._trans_impact(section, root_midi, rng)
        elif trans_type == "roll":
            self._trans_roll(section, rng)

    def _trans_buildup(
        self,
        section: Section,
        root_midi: int,
        rng: Random,
    ) -> None:
        """Rising energy buildup - increasing density and velocity."""
        total_steps = section.total_steps
        steps_per_bar = section.steps_per_bar

        # Start sparse, end dense
        for step_abs in range(total_steps):
            bar = step_abs // steps_per_bar + 1
            step = step_abs % steps_per_bar

            # Probability increases through transition
            progress = step_abs / total_steps
            prob = 0.2 + (progress * 0.6)

            if rng.random() < prob:
                velocity = int(70 + (progress * 50))
                velocity = min(127, velocity + rng.randint(-5, 5))

                event_l = Event(
                    bar=bar,
                    step=step,
                    dur_steps=1,
                    track="gtr_od_l",
                    event_type=EventType.NOTE,
                    midi_note=root_midi,
                    velocity=velocity,
                    channel=0,
                    tags={"muted", "buildup"},
                )
                section.add_event(event_l)
                section.add_event(event_l.clone(track="gtr_od_r", channel=1))

        # Add drum buildup
        self._add_drum_buildup(section, rng)

    def _trans_breakdown(
        self,
        section: Section,
        root_midi: int,
        note_pool: list[int],
        rng: Random,
    ) -> None:
        """Dropping energy breakdown - sparse with sustain."""
        # Single sustained chord at start
        duration = section.total_steps

        # Power chord
        for note in [root_midi, root_midi + 7]:
            event_l = Event(
                bar=1,
                step=0,
                dur_steps=duration,
                track="gtr_od_l",
                event_type=EventType.NOTE,
                midi_note=note,
                velocity=100,
                channel=0,
                tags={"accent", "ring", "breakdown"},
            )
            section.add_event(event_l)
            section.add_event(event_l.clone(track="gtr_od_r", channel=1))

        # Cymbal crash
        self._add_crash(section, 1, 0)

    def _trans_stutter(
        self,
        section: Section,
        root_midi: int,
        rng: Random,
    ) -> None:
        """Syncopated stops and starts."""
        # Hit patterns with gaps
        patterns = [
            [1, 0, 0, 1, 0, 0, 0, 0],
            [1, 1, 0, 0, 1, 0, 0, 0],
            [1, 0, 1, 0, 0, 0, 1, 0],
        ]
        pattern = rng.choice(patterns)

        step = 0
        while step < section.total_steps:
            bar = step // section.steps_per_bar + 1
            step_in_bar = step % section.steps_per_bar
            pat_pos = step % len(pattern)

            if pattern[pat_pos]:
                event_l = Event(
                    bar=bar,
                    step=step_in_bar,
                    dur_steps=1,
                    track="gtr_od_l",
                    event_type=EventType.NOTE,
                    midi_note=root_midi,
                    velocity=120,
                    channel=0,
                    tags={"accent", "stutter"},
                )
                section.add_event(event_l)
                section.add_event(event_l.clone(track="gtr_od_r", channel=1))

                # Kick drum sync
                self._add_kick(section, bar, step_in_bar)

            step += 2  # Half-note feel

    def _trans_slide(
        self,
        section: Section,
        root_midi: int,
        note_pool: list[int],
        rng: Random,
    ) -> None:
        """Pitch slide between notes."""
        start_note = max(note_pool) if note_pool else root_midi + 7
        end_note = root_midi

        # Chromatic slide
        slide_notes = list(range(start_note, end_note - 1, -1))
        steps_per_note = max(1, section.total_steps // len(slide_notes))

        for i, note in enumerate(slide_notes):
            step_abs = i * steps_per_note
            bar = step_abs // section.steps_per_bar + 1
            step = step_abs % section.steps_per_bar

            is_last = (i == len(slide_notes) - 1)
            dur = section.total_steps - step_abs if is_last else 1

            event_l = Event(
                bar=bar,
                step=step,
                dur_steps=dur,
                track="gtr_od_l",
                event_type=EventType.NOTE,
                midi_note=note,
                velocity=95 if not is_last else 110,
                channel=0,
                tags={"slide"} if not is_last else {"landing"},
            )
            section.add_event(event_l)
            section.add_event(event_l.clone(track="gtr_od_r", channel=1))

    def _trans_fill(self, section: Section, rng: Random) -> None:
        """Drum-focused fill bridge."""
        # Minimal guitar - just downbeats
        for bar in range(1, section.bars + 1):
            # Hit on beat 1 only
            pass  # Guitar silent, drums do the work

        # Add drum fill pattern
        self._add_drum_fill(section, rng)

    def _trans_echo(
        self,
        section: Section,
        root_midi: int,
        note_pool: list[int],
        rng: Random,
    ) -> None:
        """Motif echo with decreasing velocity."""
        # 3-4 echoing hits
        num_echoes = rng.randint(3, 4)
        spacing = section.total_steps // (num_echoes + 1)

        note = rng.choice(note_pool) if note_pool else root_midi

        for i in range(num_echoes):
            step_abs = i * spacing
            bar = step_abs // section.steps_per_bar + 1
            step = step_abs % section.steps_per_bar

            velocity = 110 - (i * 20)
            velocity = max(50, velocity)

            event_l = Event(
                bar=bar,
                step=step,
                dur_steps=spacing - 1,
                track="gtr_od_l",
                event_type=EventType.NOTE,
                midi_note=note,
                velocity=velocity,
                channel=0,
                tags={"echo"},
            )
            section.add_event(event_l)
            section.add_event(event_l.clone(track="gtr_od_r", channel=1))

    def _trans_impact(
        self,
        section: Section,
        root_midi: int,
        rng: Random,
    ) -> None:
        """Single heavy impact hit."""
        # Power chord with full ring
        duration = section.total_steps

        for note in [root_midi, root_midi + 7, root_midi + 12]:
            event_l = Event(
                bar=1,
                step=0,
                dur_steps=duration,
                track="gtr_od_l",
                event_type=EventType.NOTE,
                midi_note=note,
                velocity=127,
                channel=0,
                tags={"accent", "impact", "ring"},
            )
            section.add_event(event_l)
            section.add_event(event_l.clone(track="gtr_od_r", channel=1))

        # Crash and kick
        self._add_crash(section, 1, 0)
        self._add_kick(section, 1, 0)

        # Note: Bass is added at the end via _add_bass_track for all guitar events

    def _trans_roll(self, section: Section, rng: Random) -> None:
        """Snare/tom roll transition."""
        # Guitar silent, drums roll
        self._add_drum_roll(section, rng)

    # Drum helper methods
    def _add_drum_buildup(self, section: Section, rng: Random) -> None:
        """Add drum buildup pattern."""
        total_steps = section.total_steps

        for step_abs in range(0, total_steps, 2):
            bar = step_abs // section.steps_per_bar + 1
            step = step_abs % section.steps_per_bar
            progress = step_abs / total_steps

            # Snare density increases
            if rng.random() < (0.2 + progress * 0.6):
                velocity = int(70 + progress * 50)
                snare = Event(
                    bar=bar,
                    step=step,
                    dur_steps=1,
                    track="drums",
                    event_type=EventType.NOTE,
                    midi_note=38,  # Snare
                    velocity=min(127, velocity),
                    channel=9,
                    tags={"buildup"},
                )
                section.add_event(snare)

    def _add_drum_fill(self, section: Section, rng: Random) -> None:
        """Add drum fill pattern."""
        toms = [45, 47, 48, 50]  # Low to high toms
        steps_per_bar = section.steps_per_bar

        for bar in range(1, section.bars + 1):
            for step in range(0, steps_per_bar, 2):
                tom = rng.choice(toms)
                velocity = rng.randint(90, 110)

                event = Event(
                    bar=bar,
                    step=step,
                    dur_steps=1,
                    track="drums",
                    event_type=EventType.NOTE,
                    midi_note=tom,
                    velocity=velocity,
                    channel=9,
                    tags={"fill"},
                )
                section.add_event(event)

    def _add_drum_roll(self, section: Section, rng: Random) -> None:
        """Add drum roll pattern."""
        for step_abs in range(section.total_steps):
            bar = step_abs // section.steps_per_bar + 1
            step = step_abs % section.steps_per_bar

            velocity = 80 + rng.randint(0, 30)
            snare = Event(
                bar=bar,
                step=step,
                dur_steps=1,
                track="drums",
                event_type=EventType.NOTE,
                midi_note=38,
                velocity=min(127, velocity),
                channel=9,
                tags={"roll"},
            )
            section.add_event(snare)

    def _add_crash(self, section: Section, bar: int, step: int) -> None:
        """Add crash cymbal."""
        crash = Event(
            bar=bar,
            step=step,
            dur_steps=8,
            track="drums",
            event_type=EventType.NOTE,
            midi_note=49,  # Crash 1
            velocity=110,
            channel=9,
            tags={"crash"},
        )
        section.add_event(crash)

    def _add_kick(self, section: Section, bar: int, step: int) -> None:
        """Add kick drum."""
        kick = Event(
            bar=bar,
            step=step,
            dur_steps=1,
            track="drums",
            event_type=EventType.NOTE,
            midi_note=36,  # Kick
            velocity=120,
            channel=9,
            tags={"accent"},
        )
        section.add_event(kick)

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

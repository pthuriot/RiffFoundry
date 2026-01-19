"""Open Chord Pulse Generator - Alternating open chord hits with muted chugs.

Creates the classic modern metal pattern of letting an open chord ring,
then filling with palm-muted staccato hits, creating a pulse-like feel.
Common in djent, metalcore, and progressive metal.
"""

from random import Random
from typing import Any

from rifffoundry.core.models import Event, Section, SectionRole, EventType, Preset
from rifffoundry.core.params import SongParams, Slot
from rifffoundry.generators.base import SectionGenerator, GeneratorResult
from rifffoundry.utils.music_theory import note_name_to_midi, build_note_pool


class OpenChordPulseGenerator(SectionGenerator):
    """Generate open chord + muted pulse riffs.

    This generator:
    1. Places open chord hits on strong beats (let ring)
    2. Fills between chords with palm-muted staccato notes
    3. Creates a "breathing" pattern with chord sustain
    4. Supports power chords and single-note drops

    Pattern example (4/4 with [4,4,4,4] grouping):
    | CHORD---mute-mute-mute | mute-mute-CHORD---mute |
    """

    # Chord types available
    CHORD_TYPES = [
        "power",      # Root + 5th
        "power_oct",  # Root + 5th + octave
        "drop",       # Single low note let ring
        "dyad",       # Two-note tension chord
    ]

    def name(self) -> str:
        return "GEN_OPENCHORD_PULSE"

    def tags(self) -> set[str]:
        return {"riff", "chord", "djent", "atmospheric", "breathing"}

    def suitable(self, params: SongParams, slot: Slot) -> bool:
        """Best for verse, chorus, breakdown - needs space."""
        role = slot.role
        return role in (
            "VERSE", "CHORUS", "BREAKDOWN", "RIFF",
            "PRECHORUS", "POST_CHORUS"
        )

    def weight(self, params: SongParams, slot: Slot) -> float:
        """Higher weight for choruses and pre-choruses."""
        role = slot.role
        if role in ("CHORUS", "PRECHORUS"):
            return 1.8
        if role in ("VERSE", "BREAKDOWN"):
            return 1.3
        return 1.0

    def generate(
        self,
        params: SongParams,
        slot: Slot,
        style_pack: Any | None,
        rng: Random,
    ) -> GeneratorResult:
        """Generate an open chord pulse section.

        Args:
            params: Song parameters
            slot: Slot configuration
            style_pack: Optional style pack
            rng: Seeded random generator

        Returns:
            GeneratorResult with generated section
        """
        bars = slot.choose_bars(rng)
        section = self._create_section(slot, params, bars, rng)

        # Get preset for configuration
        preset = self._get_preset(params, rng)

        # Choose generation parameters (influenced by preset)
        chord_type = rng.choice(self.CHORD_TYPES)
        chord_duration = rng.choice([4, 6, 8])  # Steps to let ring
        # Mute density should be LOW for breathing space (0.25-0.45)
        # Not the same as palm_mute_probability which is about tone
        mute_density = rng.uniform(0.25, 0.45)
        grouping = preset.grouping_pattern if preset else self._choose_grouping(rng)
        chord_interval = rng.choice([8, 12, 16])  # Steps between chord hits

        # Build note pool from preset intervals
        root_midi = note_name_to_midi(params.tuning[0])
        intervals = preset.interval_set if preset and preset.interval_set else params.scale_intervals[:5]
        note_pool = build_note_pool(
            root_midi=root_midi,
            intervals=intervals,
            octave_range=1,
        )

        # Determine chord pattern (which steps get chords)
        chord_positions = self._plan_chord_positions(
            total_steps=section.total_steps,
            steps_per_bar=section.steps_per_bar,
            chord_interval=chord_interval,
            grouping=grouping,
            rng=rng,
        )

        # Generate events
        self._generate_chord_pulse_events(
            section=section,
            chord_positions=chord_positions,
            chord_type=chord_type,
            chord_duration=chord_duration,
            mute_density=mute_density,
            root_midi=root_midi,
            note_pool=note_pool,
            params=params,
            rng=rng,
        )

        # Add bass following chord roots
        self._add_bass_track(section, root_midi, chord_positions)

        # Build trace
        trace = {
            "generator": self.name(),
            "chord_type": chord_type,
            "chord_duration": chord_duration,
            "mute_density": mute_density,
            "chord_interval": chord_interval,
            "grouping": grouping,
            "chord_count": len(chord_positions),
            "preset_name": preset.name if preset else "default",
        }
        section.trace.update(trace)

        return GeneratorResult(
            section=section,
            trace=trace,
            score=1.0,
        )

    def _get_preset(self, params: SongParams, rng: Random) -> Preset | None:
        """Get preset from params or return None.

        Args:
            params: Song parameters
            rng: Random generator

        Returns:
            Preset if specified, None otherwise
        """
        preset_id = getattr(params, "preset_id", None)
        if preset_id:
            presets = {p.preset_id: p for p in Preset.builtin_presets()}
            if preset_id in presets:
                return presets[preset_id]
        return None

    def _choose_grouping(self, rng: Random) -> list[int]:
        """Choose grouping pattern for pulse feel."""
        groupings = [
            [4, 4, 4, 4],  # Straight
            [4, 4, 8],     # Half-time pulse
            [8, 8],        # Slow pulse
            [6, 6, 4],     # Triplet feel
            [3, 3, 2],     # Djent syncopation
        ]
        return rng.choice(groupings)

    def _plan_chord_positions(
        self,
        total_steps: int,
        steps_per_bar: int,
        chord_interval: int,
        grouping: list[int],
        rng: Random,
    ) -> list[tuple[int, int]]:
        """Plan where chord hits will occur.

        Returns:
            List of (bar, step) tuples for chord positions
        """
        positions = []
        group_cycle = sum(grouping)

        step = 0
        while step < total_steps:
            bar = step // steps_per_bar + 1
            step_in_bar = step % steps_per_bar

            positions.append((bar, step_in_bar))

            # Vary interval slightly for interest
            interval = chord_interval + rng.choice([-1, 0, 0, 1])
            interval = max(4, interval)
            step += interval

        return positions

    def _generate_chord_pulse_events(
        self,
        section: Section,
        chord_positions: list[tuple[int, int]],
        chord_type: str,
        chord_duration: int,
        mute_density: float,
        root_midi: int,
        note_pool: list[int],
        params: SongParams,
        rng: Random,
    ) -> None:
        """Generate the chord and mute events.

        Args:
            section: Section to add events to
            chord_positions: Planned chord hit positions
            chord_type: Type of chord to use
            chord_duration: Steps for chord to ring
            mute_density: Density of muted fills
            root_midi: Root MIDI note
            note_pool: Available notes for variety
            params: Song parameters
            rng: Random generator
        """
        chord_set = set(chord_positions)

        # Build chord notes based on type
        chord_notes = self._build_chord_notes(chord_type, root_midi, params)

        for bar in range(1, section.bars + 1):
            for step in range(section.steps_per_bar):
                if (bar, step) in chord_set:
                    # Place chord hit
                    self._add_chord_event(
                        section=section,
                        bar=bar,
                        step=step,
                        chord_notes=chord_notes,
                        duration=chord_duration,
                        rng=rng,
                    )
                else:
                    # Check we're not overlapping a ringing chord
                    overlap = self._check_chord_overlap(
                        bar, step, chord_positions,
                        chord_duration, section.steps_per_bar
                    )

                    # Only add muted notes outside chord sustain regions
                    if not overlap and rng.random() < mute_density:
                        self._add_muted_event(
                            section=section,
                            bar=bar,
                            step=step,
                            midi_note=root_midi,
                            rng=rng,
                        )

    def _build_chord_notes(
        self,
        chord_type: str,
        root_midi: int,
        params: SongParams,
    ) -> list[int]:
        """Build chord notes based on type.

        Args:
            chord_type: Chord type name
            root_midi: Root MIDI note
            params: Song parameters

        Returns:
            List of MIDI notes in chord
        """
        if chord_type == "power":
            return [root_midi, root_midi + 7]  # Root + 5th

        elif chord_type == "power_oct":
            return [root_midi, root_midi + 7, root_midi + 12]

        elif chord_type == "drop":
            return [root_midi]  # Single note let ring

        elif chord_type == "dyad":
            # Use scale interval for tension
            interval = params.scale_intervals[1] if len(params.scale_intervals) > 1 else 1
            return [root_midi, root_midi + interval]

        return [root_midi]

    def _check_chord_overlap(
        self,
        bar: int,
        step: int,
        chord_positions: list[tuple[int, int]],
        chord_duration: int,
        steps_per_bar: int,
    ) -> bool:
        """Check if position overlaps with a ringing chord.

        Returns:
            True if overlapping
        """
        for c_bar, c_step in chord_positions:
            # Calculate absolute positions
            chord_abs = (c_bar - 1) * steps_per_bar + c_step
            current_abs = (bar - 1) * steps_per_bar + step

            if chord_abs <= current_abs < chord_abs + chord_duration:
                return True

        return False

    def _add_chord_event(
        self,
        section: Section,
        bar: int,
        step: int,
        chord_notes: list[int],
        duration: int,
        rng: Random,
    ) -> None:
        """Add chord hit events."""
        base_velocity = 115 + rng.randint(-5, 5)

        for i, midi_note in enumerate(chord_notes):
            # Slightly vary velocity for each note
            vel = base_velocity - (i * 3)
            vel = max(80, min(127, vel))

            event_l = Event(
                bar=bar,
                step=step,
                dur_steps=duration,
                track="gtr_od_l",
                event_type=EventType.NOTE,
                midi_note=midi_note,
                velocity=vel,
                channel=0,
                tags={"accent", "chord", "ring"},
            )
            section.add_event(event_l)

            event_r = event_l.clone(track="gtr_od_r", channel=1)
            section.add_event(event_r)

    def _add_muted_event(
        self,
        section: Section,
        bar: int,
        step: int,
        midi_note: int,
        rng: Random,
    ) -> None:
        """Add muted staccato event."""
        velocity = 85 + rng.randint(-10, 10)
        velocity = max(60, min(110, velocity))

        event_l = Event(
            bar=bar,
            step=step,
            dur_steps=1,  # Staccato
            track="gtr_od_l",
            event_type=EventType.NOTE,
            midi_note=midi_note,
            velocity=velocity,
            channel=0,
            tags={"muted"},
        )
        section.add_event(event_l)

        event_r = event_l.clone(track="gtr_od_r", channel=1)
        section.add_event(event_r)

    def _add_bass_track(
        self,
        section: Section,
        root_note: int,
        chord_positions: list[tuple[int, int]],
    ) -> None:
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

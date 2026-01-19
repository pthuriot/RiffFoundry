"""Tail Author Generator - Creates phrase endings for A/B/A/C patterns.

Generates the "tail" or ending portion of riff phrases, typically 1-2 bars
that conclude a 4 or 8 bar phrase with distinct musical gestures.

Common patterns:
- Sustain landing note
- Descending run to pedal
- Stop/choke ending
- Ascending resolve
- Harmonic ring-out
"""

from random import Random
from typing import Any

from rifffoundry.core.models import Event, Section, SectionRole, EventType, Preset
from rifffoundry.core.params import SongParams, Slot
from rifffoundry.generators.base import SectionGenerator, GeneratorResult
from rifffoundry.utils.music_theory import note_name_to_midi, build_note_pool


class TailAuthorGenerator(SectionGenerator):
    """Generate phrase endings/tails.

    Creates short sections (1-2 bars) designed to conclude phrases
    with distinctive endings that create variation in A/B/A/C structures.
    """

    # Tail gesture types
    GESTURES = [
        "sustain",      # Long sustained note
        "descend",      # Descending run to pedal
        "stop",         # Abrupt stop/choke
        "ascend",       # Rising melodic resolution
        "double_stop",  # Two-note power chord ending
        "tremolo",      # Fast repeated note
        "slide_down",   # Chromatic slide to pedal
    ]

    def name(self) -> str:
        return "GEN_TAIL_AUTHOR"

    def tags(self) -> set[str]:
        return {"tail", "ending", "phrase", "variation"}

    def suitable(self, params: SongParams, slot: Slot) -> bool:
        """Only for tail slots or short endings."""
        role = slot.role

        # Suitable for short sections or explicit tail roles
        if "TAIL" in role or "ENDING" in role:
            return True

        # Also suitable for short variations
        return slot.min_bars <= 2

    def weight(self, params: SongParams, slot: Slot) -> float:
        """High weight for tail-specific slots."""
        role = slot.role
        if "TAIL" in role:
            return 3.0
        if "ENDING" in role:
            return 2.5
        return 0.8

    def generate(
        self,
        params: SongParams,
        slot: Slot,
        style_pack: Any | None,
        rng: Random,
    ) -> GeneratorResult:
        """Generate a tail section.

        Args:
            params: Song parameters
            slot: Slot configuration
            style_pack: Optional style pack
            rng: Seeded random generator

        Returns:
            GeneratorResult with tail section
        """
        # Tails are typically 1-2 bars
        bars = min(2, slot.choose_bars(rng))
        section = self._create_section(slot, params, bars, rng)

        # Get preset for configuration
        preset = self._get_preset(params, rng)

        # Choose gesture type
        gesture = rng.choice(self.GESTURES)

        # Build note pool from preset intervals
        root_midi = note_name_to_midi(params.tuning[0])
        intervals = preset.interval_set if preset and preset.interval_set else params.scale_intervals[:5]
        note_pool = build_note_pool(
            root_midi=root_midi,
            intervals=intervals,
            octave_range=1,
        )

        # Generate based on gesture
        self._generate_gesture(
            section=section,
            gesture=gesture,
            root_midi=root_midi,
            note_pool=note_pool,
            rng=rng,
        )

        # Add bass support
        self._add_bass_support(section, root_midi)

        trace = {
            "generator": self.name(),
            "gesture": gesture,
            "bars": bars,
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

    def _generate_gesture(
        self,
        section: Section,
        gesture: str,
        root_midi: int,
        note_pool: list[int],
        rng: Random,
    ) -> None:
        """Generate events for specific gesture.

        Args:
            section: Section to add events to
            gesture: Gesture type
            root_midi: Root MIDI note
            note_pool: Available notes
            rng: Random generator
        """
        if gesture == "sustain":
            self._gesture_sustain(section, note_pool, rng)
        elif gesture == "descend":
            self._gesture_descend(section, root_midi, note_pool, rng)
        elif gesture == "stop":
            self._gesture_stop(section, root_midi, rng)
        elif gesture == "ascend":
            self._gesture_ascend(section, note_pool, rng)
        elif gesture == "double_stop":
            self._gesture_double_stop(section, root_midi, rng)
        elif gesture == "tremolo":
            self._gesture_tremolo(section, root_midi, rng)
        elif gesture == "slide_down":
            self._gesture_slide_down(section, root_midi, note_pool, rng)

    def _gesture_sustain(
        self,
        section: Section,
        note_pool: list[int],
        rng: Random,
    ) -> None:
        """Long sustained note ending."""
        note = rng.choice(note_pool)
        duration = section.total_steps  # Ring for whole section

        event_l = Event(
            bar=1,
            step=0,
            dur_steps=duration,
            track="gtr_od_l",
            event_type=EventType.NOTE,
            midi_note=note,
            velocity=110,
            channel=0,
            tags={"accent", "sustain", "ring"},
        )
        section.add_event(event_l)
        section.add_event(event_l.clone(track="gtr_od_r", channel=1))

    def _gesture_descend(
        self,
        section: Section,
        root_midi: int,
        note_pool: list[int],
        rng: Random,
    ) -> None:
        """Descending run to pedal note."""
        # Sort notes descending
        sorted_notes = sorted(note_pool, reverse=True)

        # Use 3-5 notes descending to root
        num_notes = min(len(sorted_notes), rng.randint(3, 5))
        notes = sorted_notes[:num_notes]
        notes.append(root_midi)  # End on root

        steps_per_note = max(1, section.total_steps // len(notes))
        step = 0

        for i, note in enumerate(notes):
            dur = steps_per_note if i < len(notes) - 1 else section.total_steps - step
            velocity = 100 - (i * 5)  # Slight decrescendo

            event_l = Event(
                bar=(step // section.steps_per_bar) + 1,
                step=step % section.steps_per_bar,
                dur_steps=dur,
                track="gtr_od_l",
                event_type=EventType.NOTE,
                midi_note=note,
                velocity=max(70, velocity),
                channel=0,
                tags={"descend"} if i < len(notes) - 1 else {"landing"},
            )
            section.add_event(event_l)
            section.add_event(event_l.clone(track="gtr_od_r", channel=1))

            step += steps_per_note

    def _gesture_stop(
        self,
        section: Section,
        root_midi: int,
        rng: Random,
    ) -> None:
        """Abrupt stop/choke ending."""
        # Strong hit followed by silence
        event_l = Event(
            bar=1,
            step=0,
            dur_steps=2,  # Very short
            track="gtr_od_l",
            event_type=EventType.NOTE,
            midi_note=root_midi,
            velocity=127,  # Max velocity for impact
            channel=0,
            tags={"accent", "stop"},
        )
        section.add_event(event_l)
        section.add_event(event_l.clone(track="gtr_od_r", channel=1))

    def _gesture_ascend(
        self,
        section: Section,
        note_pool: list[int],
        rng: Random,
    ) -> None:
        """Rising melodic resolution."""
        # Sort ascending, pick 3-4 notes
        sorted_notes = sorted(note_pool)
        num_notes = min(len(sorted_notes), rng.randint(3, 4))
        notes = sorted_notes[-num_notes:]  # Take highest notes

        steps_per_note = max(1, section.total_steps // len(notes))
        step = 0

        for i, note in enumerate(notes):
            is_last = (i == len(notes) - 1)
            dur = section.total_steps - step if is_last else steps_per_note
            velocity = 90 + (i * 5)  # Crescendo

            event_l = Event(
                bar=(step // section.steps_per_bar) + 1,
                step=step % section.steps_per_bar,
                dur_steps=dur,
                track="gtr_od_l",
                event_type=EventType.NOTE,
                midi_note=note,
                velocity=min(120, velocity),
                channel=0,
                tags={"ascend"} if not is_last else {"resolve", "ring"},
            )
            section.add_event(event_l)
            section.add_event(event_l.clone(track="gtr_od_r", channel=1))

            step += steps_per_note

    def _gesture_double_stop(
        self,
        section: Section,
        root_midi: int,
        rng: Random,
    ) -> None:
        """Power chord landing."""
        # Root + fifth
        fifth = root_midi + 7
        duration = section.total_steps

        for note in [root_midi, fifth]:
            event_l = Event(
                bar=1,
                step=0,
                dur_steps=duration,
                track="gtr_od_l",
                event_type=EventType.NOTE,
                midi_note=note,
                velocity=115,
                channel=0,
                tags={"accent", "chord", "ring"},
            )
            section.add_event(event_l)
            section.add_event(event_l.clone(track="gtr_od_r", channel=1))

    def _gesture_tremolo(
        self,
        section: Section,
        root_midi: int,
        rng: Random,
    ) -> None:
        """Fast repeated note (tremolo picking)."""
        # Every 2 steps for fast picking feel
        for step in range(0, section.total_steps, 2):
            bar = (step // section.steps_per_bar) + 1
            step_in_bar = step % section.steps_per_bar

            velocity = rng.randint(85, 100)

            event_l = Event(
                bar=bar,
                step=step_in_bar,
                dur_steps=1,
                track="gtr_od_l",
                event_type=EventType.NOTE,
                midi_note=root_midi,
                velocity=velocity,
                channel=0,
                tags={"tremolo"},
            )
            section.add_event(event_l)
            section.add_event(event_l.clone(track="gtr_od_r", channel=1))

    def _gesture_slide_down(
        self,
        section: Section,
        root_midi: int,
        note_pool: list[int],
        rng: Random,
    ) -> None:
        """Chromatic slide down to pedal."""
        # Start from a note in pool, slide chromatically down
        start_note = max(note_pool)
        slide_length = start_note - root_midi

        # Limit to reasonable slide length
        slide_length = min(slide_length, 7)
        notes = list(range(root_midi + slide_length, root_midi - 1, -1))

        steps_per_note = max(1, section.total_steps // len(notes))
        step = 0

        for i, note in enumerate(notes):
            is_last = (i == len(notes) - 1)
            dur = section.total_steps - step if is_last else 1  # Staccato slides

            event_l = Event(
                bar=(step // section.steps_per_bar) + 1,
                step=step % section.steps_per_bar,
                dur_steps=dur if is_last else 1,
                track="gtr_od_l",
                event_type=EventType.NOTE,
                midi_note=note,
                velocity=100 if not is_last else 110,
                channel=0,
                tags={"slide"} if not is_last else {"landing"},
            )
            section.add_event(event_l)
            section.add_event(event_l.clone(track="gtr_od_r", channel=1))

            step += steps_per_note

    def _add_bass_support(self, section: Section, root_note: int) -> None:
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

"""Djent Token Core Generator - Primary token-based riff generation.

The core generator for djent/modern metal riffs. Uses the token language
(R/P/F/X/H/S/D) to build riffs based on grouping patterns, presets,
and optional style pack influences.

This is the main workhorse generator that produces classic djent rhythms.
"""

from random import Random
from typing import Any

from rifffoundry.core.models import Event, Section, SectionRole, EventType, Preset
from rifffoundry.core.params import SongParams, Slot
from rifffoundry.core.tokens import Token, TokenEvent
from rifffoundry.generators.base import SectionGenerator, GeneratorResult
from rifffoundry.utils.music_theory import note_name_to_midi, build_note_pool


class DjentTokenCoreGenerator(SectionGenerator):
    """Generate riffs using the token language with djent characteristics.

    This generator:
    1. Reads preset parameters (or defaults)
    2. Generates token sequences based on grouping patterns
    3. Applies accent, rest, and mute policies
    4. Converts tokens to MIDI events with note pool selection
    5. Optionally applies style pack influences

    Designed to produce:
    - Syncopated rhythms with polyrhythmic groupings
    - Palm-muted chugs with accent spikes
    - Occasional fretted notes for melodic interest
    - Dead notes and stops for percussive impact
    """

    # Token distribution profiles
    # REAL DATA: median 7.4 notes/bar = 46% density = 54% rests
    # These profiles are adjusted to match real pattern data
    PROFILES = {
        "heavy": {"P": 0.35, "R": 0.50, "F": 0.05, "X": 0.05, "D": 0.05, "H": 0.00},
        "melodic": {"P": 0.25, "R": 0.50, "F": 0.15, "X": 0.03, "D": 0.02, "H": 0.05},
        "sparse": {"P": 0.20, "R": 0.65, "F": 0.05, "X": 0.05, "D": 0.05, "H": 0.00},
        "chaos": {"P": 0.25, "R": 0.45, "F": 0.12, "X": 0.10, "D": 0.08, "H": 0.00},
        "groove": {"P": 0.30, "R": 0.55, "F": 0.08, "X": 0.03, "D": 0.02, "H": 0.02},
    }

    def name(self) -> str:
        return "GEN_DJENT_TOKEN_CORE"

    def tags(self) -> set[str]:
        return {"riff", "djent", "token", "core", "syncopation", "polyrhythm"}

    def suitable(self, params: SongParams, slot: Slot) -> bool:
        """Suitable for main riff sections."""
        role = slot.role
        return role in (
            "VERSE", "CHORUS", "BREAKDOWN", "RIFF",
            "PRECHORUS", "POST_CHORUS", "INTRO", "BRIDGE"
        )

    def weight(self, params: SongParams, slot: Slot) -> float:
        """High weight for primary sections."""
        role = slot.role
        if role in ("RIFF", "BREAKDOWN", "VERSE"):
            return 2.0
        if role in ("CHORUS", "BRIDGE"):
            return 1.5
        return 1.0

    def generate(
        self,
        params: SongParams,
        slot: Slot,
        style_pack: Any | None,
        rng: Random,
    ) -> GeneratorResult:
        """Generate a token-based djent section.

        Args:
            params: Song parameters
            slot: Slot configuration
            style_pack: Optional style pack for influence
            rng: Seeded random generator

        Returns:
            GeneratorResult with generated section
        """
        bars = slot.choose_bars(rng)
        section = self._create_section(slot, params, bars, rng)

        # Get or create preset
        preset = self._get_preset(params, slot, rng)

        # Choose profile
        profile_name = self._choose_profile(slot, rng)
        profile = self.PROFILES[profile_name]

        # Apply style pack influence if available
        if style_pack:
            profile = self._blend_with_style_pack(profile, style_pack, rng)

        # Build note pool
        root_midi = note_name_to_midi(params.tuning[0])
        note_pool = build_note_pool(
            root_midi=root_midi,
            intervals=preset.interval_set if preset.interval_set else params.scale_intervals[:4],
            octave_range=1,
        )

        # Generate token sequence
        token_sequence = self._generate_token_sequence(
            bars=bars,
            steps_per_bar=section.steps_per_bar,
            grouping=preset.grouping_pattern,
            profile=profile,
            preset=preset,
            rng=rng,
        )

        # Convert to events (pass style_pack for interval-guided selection)
        self._tokens_to_events(
            section=section,
            token_sequence=token_sequence,
            note_pool=note_pool,
            pedal_note=root_midi,
            preset=preset,
            rng=rng,
            style_pack=style_pack,
        )

        # Apply post-processing
        self._apply_accents_from_grouping(section, preset.grouping_pattern)
        self._apply_palm_mutes(section, preset.palm_mute_probability, rng)
        self._enforce_constraints(section, preset, rng)

        # Add bass track
        self._add_bass_track(section, root_midi)

        # Build trace
        trace = {
            "generator": self.name(),
            "profile": profile_name,
            "grouping": preset.grouping_pattern,
            "note_pool_size": len(note_pool),
            "token_count": len(token_sequence),
            "preset_name": preset.name if hasattr(preset, "name") else "default",
        }
        section.trace.update(trace)

        return GeneratorResult(
            section=section,
            trace=trace,
            score=1.0,
        )

    def _get_preset(self, params: SongParams, slot: Slot, rng: Random) -> Preset:
        """Get preset from params or use default."""
        # Check if preset specified
        preset_id = getattr(params, "preset_id", None)
        if preset_id:
            presets = {p.preset_id: p for p in Preset.builtin_presets()}
            if preset_id in presets:
                return presets[preset_id]

        # Choose based on slot
        presets = list(Preset.builtin_presets())
        if slot.role in ("BREAKDOWN", "VERSE"):
            # Prefer djent presets
            djent_presets = [p for p in presets if "djent" in p.preset_id.lower()]
            if djent_presets:
                return rng.choice(djent_presets)

        return rng.choice(presets)

    def _choose_profile(self, slot: Slot, rng: Random) -> str:
        """Choose token profile based on slot."""
        role = slot.role

        if role in ("BREAKDOWN",):
            options = ["heavy", "heavy", "sparse", "chaos"]
        elif role in ("CHORUS",):
            options = ["melodic", "groove", "heavy"]
        elif role in ("VERSE",):
            options = ["groove", "heavy", "sparse"]
        elif role in ("BRIDGE",):
            options = ["sparse", "melodic"]
        else:
            options = list(self.PROFILES.keys())

        return rng.choice(options)

    def _blend_with_style_pack(
        self,
        profile: dict[str, float],
        style_pack: Any,
        rng: Random,
    ) -> dict[str, float]:
        """Blend profile with style pack distributions.

        Modifies token probabilities based on style pack data.
        """
        # Get blend from style pack (set by UI) or use default
        blend = getattr(style_pack, 'blend', 0.4)

        # Blend token distribution if available
        if hasattr(style_pack, "token_distribution") and style_pack.token_distribution:
            sp_dist = style_pack.token_distribution

            blended = {}
            for token, prob in profile.items():
                sp_prob = sp_dist.get(token, prob)
                blended[token] = (1 - blend) * prob + blend * sp_prob

            # Normalize
            total = sum(blended.values())
            profile = {k: v / total for k, v in blended.items()}

        # Adjust rest probability based on library rest_ratio
        if hasattr(style_pack, "rhythm") and hasattr(style_pack.rhythm, "rest_ratio"):
            target_rest = style_pack.rhythm.rest_ratio
            if target_rest > 0:
                # Adjust R probability toward target
                current_rest = profile.get("R", 0.5)
                adjusted_rest = (1 - blend) * current_rest + blend * target_rest
                profile["R"] = adjusted_rest

                # Redistribute the change proportionally
                diff = adjusted_rest - current_rest
                non_rest_sum = sum(v for k, v in profile.items() if k != "R")
                if non_rest_sum > 0:
                    for k in profile:
                        if k != "R":
                            profile[k] = profile[k] * (1 - diff / non_rest_sum)

                # Normalize
                total = sum(profile.values())
                profile = {k: v / total for k, v in profile.items()}

        return profile

    def _generate_token_sequence(
        self,
        bars: int,
        steps_per_bar: int,
        grouping: list[int],
        profile: dict[str, float],
        preset: Preset,
        rng: Random,
    ) -> list[TokenEvent]:
        """Generate sequence of tokens based on grouping and profile.

        Args:
            bars: Number of bars
            steps_per_bar: Steps per bar
            grouping: Rhythmic grouping pattern
            profile: Token probability distribution
            preset: Preset parameters
            rng: Random generator

        Returns:
            List of TokenEvents
        """
        sequence = []
        group_cycle = sum(grouping)

        # Build probability thresholds
        tokens = list(profile.keys())
        probs = list(profile.values())
        cumulative = []
        total = 0.0
        for p in probs:
            total += p
            cumulative.append(total)

        last_tokens = []  # For no-repeat check
        chugs_in_run = 0  # For max chugs check

        for bar in range(1, bars + 1):
            for step in range(steps_per_bar):
                global_step = (bar - 1) * steps_per_bar + step
                cycle_pos = global_step % group_cycle

                # Determine if group start (accent position)
                is_group_start = False
                cumulative_group = 0
                for group_size in grouping:
                    if cycle_pos == cumulative_group:
                        is_group_start = True
                        break
                    cumulative_group += group_size

                # Roll for token
                roll = rng.random()
                token_str = "R"
                for i, cum in enumerate(cumulative):
                    if roll <= cum:
                        token_str = tokens[i]
                        break

                token = Token(token_str)

                # Apply constraints
                # Max chugs
                if token == Token.PEDAL:
                    chugs_in_run += 1
                    if chugs_in_run > preset.max_chugs:
                        token = rng.choice([Token.REST, Token.FRETTED])
                        chugs_in_run = 0
                else:
                    chugs_in_run = 0

                # No repeat
                if preset.no_repeat_notes and token in (Token.FRETTED, Token.HIGH):
                    if len(last_tokens) >= 2 and all(t == token for t in last_tokens[-2:]):
                        token = Token.PEDAL

                last_tokens.append(token)
                if len(last_tokens) > 4:
                    last_tokens.pop(0)

                # Force group starts to be active (not rest)
                if is_group_start and token == Token.REST:
                    token = Token.PEDAL

                # Duration (usually 1 step for djent staccato)
                dur = 1
                if token == Token.SUSTAIN:
                    dur = rng.randint(2, 4)
                elif token in (Token.HIGH, Token.FRETTED) and rng.random() < 0.3:
                    dur = 2

                sequence.append(TokenEvent(
                    bar=bar,
                    step=step,
                    token=token,
                    duration=dur,
                    accent=is_group_start,
                ))

        return sequence

    def _tokens_to_events(
        self,
        section: Section,
        token_sequence: list[TokenEvent],
        note_pool: list[int],
        pedal_note: int,
        preset: Preset,
        rng: Random,
        style_pack: Any | None = None,
    ) -> None:
        """Convert token sequence to MIDI events.

        Uses style_pack interval histogram to guide note selection when available.
        """
        last_fretted_note = note_pool[0] if note_pool else pedal_note

        # Extract interval histogram from style pack for guided note selection
        interval_weights = {}
        if style_pack and hasattr(style_pack, 'pitch') and hasattr(style_pack.pitch, 'interval_histogram'):
            interval_weights = style_pack.pitch.interval_histogram or {}

        for tok_event in token_sequence:
            if tok_event.token == Token.REST:
                continue

            # Determine MIDI note
            if tok_event.token == Token.PEDAL:
                midi_note = pedal_note
            elif tok_event.token == Token.FRETTED:
                midi_note = self._select_note_by_interval(
                    last_fretted_note, note_pool, interval_weights, rng, exclude_same=True
                )
                last_fretted_note = midi_note
            elif tok_event.token == Token.HIGH:
                higher = [n for n in note_pool if n > pedal_note + 5]
                if higher:
                    midi_note = self._select_note_by_interval(
                        last_fretted_note, higher, interval_weights, rng
                    )
                else:
                    midi_note = max(note_pool)
                last_fretted_note = midi_note
            elif tok_event.token == Token.DEAD:
                midi_note = pedal_note
            elif tok_event.token == Token.STOP:
                # Stop/choke - short percussive
                midi_note = pedal_note
            elif tok_event.token == Token.SUSTAIN:
                midi_note = last_fretted_note
            else:
                continue

            # Velocity (use style pack avg if available)
            base_vel = 100
            if style_pack and hasattr(style_pack, 'articulation'):
                base_vel = int(style_pack.articulation.avg_velocity) or 100
            if tok_event.accent:
                base_vel = min(127, base_vel + 18)
            if tok_event.token == Token.HIGH:
                base_vel += 5
            velocity = base_vel + rng.randint(-5, 5)
            velocity = max(60, min(127, velocity))

            # Tags
            tags = set()
            if tok_event.accent:
                tags.add("accent")
            if tok_event.token == Token.DEAD:
                tags.add("dead")
            if tok_event.token == Token.STOP:
                tags.add("stop")

            # Create events
            event_l = Event(
                bar=tok_event.bar,
                step=tok_event.step,
                dur_steps=tok_event.duration,
                track="gtr_od_l",
                event_type=EventType.NOTE,
                midi_note=midi_note,
                velocity=velocity,
                channel=0,
                tags=tags,
            )
            section.add_event(event_l)

            event_r = event_l.clone(track="gtr_od_r", channel=1)
            section.add_event(event_r)

    def _select_note_by_interval(
        self,
        last_note: int,
        candidates: list[int],
        interval_weights: dict[int, float],
        rng: Random,
        exclude_same: bool = False,
    ) -> int:
        """Select note from candidates weighted by interval histogram.

        Uses the interval histogram from the library to prefer intervals
        that occur more frequently in the imported patterns.

        Args:
            last_note: Previous note played
            candidates: Available notes to choose from
            interval_weights: {interval: probability} from style pack
            rng: Random generator
            exclude_same: If True, avoid same note as last

        Returns:
            Selected MIDI note
        """
        if not candidates:
            return last_note

        available = candidates
        if exclude_same:
            available = [n for n in candidates if n != last_note]
            if not available:
                available = candidates

        # If no interval weights, fall back to random choice
        if not interval_weights:
            return rng.choice(available)

        # Calculate weights for each candidate based on interval
        weights = []
        for note in available:
            interval = note - last_note
            # Look up weight, default to small value for unseen intervals
            weight = interval_weights.get(interval, 0.01)
            weights.append(weight)

        # Normalize weights
        total = sum(weights)
        if total <= 0:
            return rng.choice(available)

        # Weighted random selection
        r = rng.random() * total
        cumulative = 0.0
        for note, weight in zip(available, weights):
            cumulative += weight
            if r <= cumulative:
                return note

        return available[-1]

    def _apply_accents_from_grouping(
        self,
        section: Section,
        grouping: list[int],
    ) -> None:
        """Apply accent tags based on grouping pattern."""
        group_cycle = sum(grouping)
        accent_positions = set()

        cumulative = 0
        for group_size in grouping:
            accent_positions.add(cumulative)
            cumulative += group_size

        for event in section.events:
            if event.track.startswith("gtr_od"):
                global_step = (event.bar - 1) * section.steps_per_bar + event.step
                cycle_pos = global_step % group_cycle
                if cycle_pos in accent_positions:
                    event.tags.add("accent")

    def _apply_palm_mutes(
        self,
        section: Section,
        probability: float,
        rng: Random,
    ) -> None:
        """Apply palm mute tags to non-accented notes."""
        for event in section.events:
            if event.track.startswith("gtr_od"):
                if "accent" not in event.tags and "dead" not in event.tags:
                    if rng.random() < probability:
                        event.tags.add("muted")

    def _enforce_constraints(
        self,
        section: Section,
        preset: Preset,
        rng: Random,
    ) -> None:
        """Enforce any additional preset constraints."""
        # Add rest probability check (thin out if needed)
        if preset.rest_probability > 0.3:
            events_to_remove = []
            for event in section.events:
                if "accent" not in event.tags:
                    if rng.random() < (preset.rest_probability - 0.3):
                        events_to_remove.append(event)

            for event in events_to_remove:
                section.events.remove(event)

    def _add_bass_track(self, section: Section, root_note: int) -> None:
        """Add bass track following guitar rhythm EXACTLY.

        Bass plays on EVERY guitar hit - this is the core "locked" behavior.
        """
        gtr_events = [e for e in section.events if e.track == "gtr_od_l"]

        for gtr_event in gtr_events:
            # Bass plays on EVERY guitar hit - locked rhythm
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

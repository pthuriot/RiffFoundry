"""Sidewalk Pattern Generator - Convert binary patterns to chugs/rests.

Inspired by the "translate visual step-patterns into chug/rest/deadnote rhythms"
approach. Takes a binary pattern (1s and 0s) and converts to riff tokens,
then to actual MIDI events.

Can optionally sample from the imported pattern library for rhythm inspiration.
"""

from random import Random
from typing import Any

from rifffoundry.core.models import Event, Section, SectionRole, EventType, Preset
from rifffoundry.core.params import SongParams, Slot
from rifffoundry.core.tokens import Token, TokenStream
from rifffoundry.generators.base import SectionGenerator, GeneratorResult
from rifffoundry.utils.music_theory import note_name_to_midi, build_note_pool
from rifffoundry.patterns import get_pattern_sampler, RiffStyle


class SidewalkPatternGenerator(SectionGenerator):
    """Generate riffs from binary patterns.

    This generator:
    1. Creates or receives a binary bit pattern
    2. Maps 1s to chugs (pedal notes) and 0s to rests/dead notes
    3. Applies grouping patterns for accents
    4. Creates guitar and bass events

    The name comes from the idea of using visual patterns (like sidewalk tiles)
    as rhythm sources.
    """

    def name(self) -> str:
        return "GEN_SIDEWALK_PATTERN"

    def tags(self) -> set[str]:
        return {"riff", "rhythm", "chug", "djent", "pattern"}

    def suitable(self, params: SongParams, slot: Slot) -> bool:
        """Suitable for most roles except intro/outro."""
        role = slot.role
        return role not in ("INTRO", "OUTRO", "BRIDGE")

    def weight(self, params: SongParams, slot: Slot) -> float:
        """Higher weight for verse/breakdown roles."""
        role = slot.role
        if role in ("BREAKDOWN", "VERSE"):
            return 1.5
        if role in ("RIFF",):
            return 1.2
        return 1.0

    def generate(
        self,
        params: SongParams,
        slot: Slot,
        style_pack: Any | None,
        rng: Random,
    ) -> GeneratorResult:
        """Generate a section from binary pattern.

        Args:
            params: Song parameters
            slot: Slot configuration
            style_pack: Optional style pack (unused currently)
            rng: Seeded random generator

        Returns:
            GeneratorResult with generated section
        """
        # Determine bars and create section
        bars = slot.choose_bars(rng)
        section = self._create_section(slot, params, bars, rng)

        # Get preset for configuration
        preset = self._get_preset(params, rng)

        # Generate parameters from preset
        density = self._choose_density(slot, preset, rng)
        grouping = preset.grouping_pattern if preset else self._choose_grouping(rng)
        dead_note_probability = preset.rest_probability if preset else rng.uniform(0.1, 0.3)
        palm_mute_probability = preset.palm_mute_probability if preset else 0.85

        # Generate binary pattern (optionally sampling from library)
        total_steps = section.total_steps
        use_library = getattr(params, 'use_pattern_library', True)
        library_blend = getattr(params, 'pattern_library_blend', 0.3)
        bits = self._generate_bit_pattern(
            total_steps, density, grouping, rng,
            use_library=use_library, library_blend=library_blend
        )

        # Convert to token stream
        token_stream = TokenStream.from_bits(
            bits=bits,
            bars=bars,
            steps_per_bar=section.steps_per_bar,
            one_token=Token.PEDAL,
            zero_token=Token.REST,
            dead_probability=dead_note_probability,
            rng=rng,
        )

        # Build note pool from preset intervals or scale
        root_midi = note_name_to_midi(params.tuning[0])  # Lowest string
        intervals = preset.interval_set if preset and preset.interval_set else params.scale_intervals[:4]
        note_pool = build_note_pool(
            root_midi=root_midi,
            intervals=intervals,
            octave_range=1,
        )

        # Convert tokens to events
        self._tokens_to_events(
            section=section,
            token_stream=token_stream,
            note_pool=note_pool,
            pedal_note=root_midi,
            rng=rng,
        )

        # Apply accents based on grouping and preset policy
        accent_policy = preset.accent_policy if preset else "first_of_group"
        self._apply_accents(section, grouping, accent_policy=accent_policy)

        # Apply palm mutes to non-accented notes
        self._apply_palm_mutes(section, probability=palm_mute_probability, rng=rng)

        # Add bass track (follows guitar pedal notes)
        self._add_bass_track(section, root_midi)

        # Build trace
        trace = {
            "generator": self.name(),
            "density": density,
            "grouping": grouping,
            "dead_note_probability": dead_note_probability,
            "palm_mute_probability": palm_mute_probability,
            "note_pool_size": len(note_pool),
            "preset_name": preset.name if preset else "default",
            "token_stream": token_stream.to_string(),
            "use_pattern_library": use_library,
            "pattern_library_blend": library_blend,
        }
        section.trace.update(trace)

        return GeneratorResult(
            section=section,
            trace=trace,
            score=1.0,
        )

    def _get_preset(self, params: SongParams, rng: Random) -> Preset:
        """Get preset from params or choose a random djent preset.

        Always returns a preset to ensure proper djent characteristics.
        If no preset specified, randomly picks from built-in djent presets.

        Args:
            params: Song parameters
            rng: Random generator

        Returns:
            Preset (never None - always uses djent characteristics)
        """
        preset_id = getattr(params, "preset_id", None)
        all_presets = Preset.builtin_presets()

        if preset_id:
            presets = {p.preset_id: p for p in all_presets}
            if preset_id in presets:
                return presets[preset_id]

        # No preset specified - pick a random djent preset
        # This ensures we always have proper djent characteristics
        return rng.choice(all_presets)

    def _choose_density(self, slot: Slot, preset: Preset | None, rng: Random) -> float:
        """Choose pattern density based on slot energy and preset.

        Args:
            slot: Slot configuration
            preset: Optional preset
            rng: Random generator

        Returns:
            Density value (0.3 to 0.8)
        """
        # Use preset rest probability to adjust density
        # Higher rest probability = lower density
        if preset:
            base_density = 1.0 - preset.rest_probability
            return min(0.85, max(0.35, base_density + rng.uniform(-0.05, 0.05)))

        base = slot.energy_target * 0.4 + 0.3
        return min(0.8, max(0.3, base + rng.uniform(-0.1, 0.1)))

    def _choose_grouping(self, rng: Random) -> list[int]:
        """Choose a rhythmic grouping pattern.

        Returns common djent/metal groupings.
        """
        groupings = [
            [3, 3, 2],  # Classic djent
            [4, 4, 4, 4],  # Straight
            [5, 3],  # Syncopated
            [3, 3, 3, 3, 4],  # Extended
            [5, 5, 6],  # Odd feel
            [4, 3, 3, 3, 3],  # Meshuggah-esque
            [7, 9],  # Very odd
        ]
        return rng.choice(groupings)

    def _generate_bit_pattern(
        self,
        length: int,
        density: float,
        grouping: list[int],
        rng: Random,
        use_library: bool = True,
        library_blend: float = 0.7,
    ) -> list[int]:
        """Generate binary pattern using MINED library statistics.

        Uses statistical learning from imported patterns to generate
        NEW, UNIQUE patterns that sound like the library.

        Strategies:
        1. Sample full bar patterns from mined distribution
        2. Chain n-grams together using Markov-like approach
        3. Fall back to grouping-based generation

        Args:
            length: Total steps
            density: Target density (0.0 to 1.0)
            grouping: Rhythmic grouping
            rng: Random generator
            use_library: Whether to use mined library data
            library_blend: How much to rely on library (0.0-1.0)

        Returns:
            List of 0s and 1s
        """
        if use_library:
            try:
                # Use ONLY guitar patterns - not combined with drum patterns
                # This ensures guitar rhythms sound like guitar, not kicks
                from rifffoundry.style.library_miner import get_library_miner
                miner = get_library_miner()
                mined = miner.mine_guitar_library()

                if mined.total_patterns_analyzed > 0:
                    return self._generate_from_mined_data(
                        length, density, grouping, rng, mined, library_blend
                    )
            except Exception as e:
                from rifffoundry.utils.debug_logger import debug
                debug(f"Library mining unavailable: {e}")

        # Fallback: grouping-based generation
        return self._generate_from_grouping(length, density, grouping, rng)

    def _generate_from_mined_data(
        self,
        length: int,
        density: float,
        grouping: list[int],
        rng: Random,
        mined,  # MinedRhythmData
        blend: float,
    ) -> list[int]:
        """Generate pattern using mined library statistics.

        Creates NEW patterns by statistically sampling from learned data.

        Strategies (weighted by blend):
        1. Sample from "interesting" bar patterns (high variety)
        2. Generate using Markov chain (learned transitions)
        3. Chain n-grams together (statistical)
        4. Grouping-based generation (fallback)
        """
        steps_per_bar = 16
        bars = length // steps_per_bar
        bits = []

        for bar_idx in range(bars):
            strategy = rng.random()

            if strategy < blend * 0.4 and mined.interesting_bar_patterns:
                # Sample from interesting (syncopated) bar patterns
                bar_bits = mined.sample_bar_pattern(rng, prefer_interesting=True)

            elif strategy < blend * 0.7 and mined.markov_transitions:
                # Generate using Markov chain - creates truly new patterns
                bar_bits = mined.generate_with_markov(rng, steps_per_bar)

            elif strategy < blend * 0.9 and mined.quadgrams:
                # Chain n-grams to create new bar
                bar_bits = mined.generate_bar_from_ngrams(rng, steps_per_bar)

            else:
                # Use grouping-based generation
                bar_bits = self._create_bar_from_grouping(grouping, density, rng)

            # Add variation on later bars (but less often)
            if bar_idx > 0 and rng.random() < 0.15:
                self._vary_bar(bar_bits, grouping, rng)

            bits.extend(bar_bits)

        # Handle remaining steps
        remaining = length - len(bits)
        if remaining > 0:
            extra = mined.generate_with_markov(rng, remaining)
            bits.extend(extra[:remaining])

        return bits[:length]

    def _generate_from_grouping(
        self,
        length: int,
        density: float,
        grouping: list[int],
        rng: Random,
    ) -> list[int]:
        """Generate pattern from grouping (fallback)."""
        core_pattern = self._create_core_pattern(grouping, density, rng)

        bits = []
        pattern_len = len(core_pattern)
        for i in range(length):
            bits.append(core_pattern[i % pattern_len])

        # Variation on later bars
        steps_per_bar = 16
        for bar in range(length // steps_per_bar):
            if bar > 0 and rng.random() < 0.3:
                bar_start = bar * steps_per_bar
                for _ in range(rng.randint(1, 2)):
                    pos = bar_start + rng.randint(0, steps_per_bar - 1)
                    if pos < length and not self._is_group_start(pos % pattern_len, grouping):
                        bits[pos] = 1 - bits[pos]

        return bits

    def _create_bar_from_grouping(
        self,
        grouping: list[int],
        density: float,
        rng: Random,
    ) -> list[int]:
        """Create a single bar from grouping pattern."""
        bits = [0] * 16
        pos = 0
        for group_size in grouping:
            if pos >= 16:
                break
            bits[pos] = 1  # Note at group start
            if group_size > 2 and rng.random() < density:
                inner = pos + rng.randint(1, group_size - 1)
                if inner < 16:
                    bits[inner] = 1
            pos += group_size
        return bits

    def _vary_bar(self, bits: list[int], grouping: list[int], rng: Random) -> None:
        """Apply subtle variation to a bar (in place)."""
        group_starts = set()
        pos = 0
        for g in grouping:
            group_starts.add(pos % 16)
            pos += g

        for _ in range(rng.randint(1, 2)):
            flip_pos = rng.randint(0, 15)
            if flip_pos not in group_starts:
                bits[flip_pos] = 1 - bits[flip_pos]

    def _create_core_pattern(
        self,
        grouping: list[int],
        density: float,
        rng: Random,
    ) -> list[int]:
        """Create a core rhythm pattern based on grouping.

        This creates intentional, musical patterns rather than
        random probabilistic patterns. Each group gets a specific
        rhythm figure that repeats.
        """
        # Pre-defined rhythm figures for different group sizes
        # Format: list of step offsets within the group that get hits
        rhythm_figures = {
            2: [
                [0],          # X.
                [0, 1],       # XX
            ],
            3: [
                [0],          # X..
                [0, 2],       # X.X
                [0, 1],       # XX.
                [0, 1, 2],    # XXX
            ],
            4: [
                [0],          # X...
                [0, 2],       # X.X.
                [0, 1, 2],    # XXX.
                [0, 2, 3],    # X.XX
                [0, 1, 2, 3], # XXXX
            ],
            5: [
                [0],          # X....
                [0, 2],       # X.X..
                [0, 3],       # X..X.
                [0, 2, 4],    # X.X.X
                [0, 1, 3],    # XX.X.
            ],
            6: [
                [0],          # X.....
                [0, 3],       # X..X..
                [0, 2, 4],    # X.X.X.
                [0, 1, 3, 4], # XX.XX.
            ],
            7: [
                [0],          # X......
                [0, 3],       # X..X...
                [0, 2, 4],    # X.X.X..
                [0, 3, 5],    # X..X.X.
            ],
            8: [
                [0],          # X.......
                [0, 4],       # X...X...
                [0, 2, 4, 6], # X.X.X.X.
                [0, 3, 5],    # X..XX...
            ],
            9: [
                [0],          # X........
                [0, 3, 6],    # X..X..X..
                [0, 4],       # X...X....
            ],
        }

        # Build pattern based on grouping
        pattern = []
        group_cycle = sum(grouping)

        for group_size in grouping:
            # Get available figures for this group size
            figures = rhythm_figures.get(group_size, [[0]])

            # Choose figure based on density
            # Higher density = more complex figure
            if density < 0.4:
                figure = figures[0]  # Sparse
            elif density < 0.6:
                figure = rng.choice(figures[:len(figures)//2 + 1])  # Medium
            else:
                figure = rng.choice(figures)  # Dense

            # Build group pattern
            group_bits = [0] * group_size
            for offset in figure:
                if offset < group_size:
                    group_bits[offset] = 1

            pattern.extend(group_bits)

        return pattern

    def _is_group_start(self, pos: int, grouping: list[int]) -> bool:
        """Check if position is the start of a group."""
        current = 0
        for size in grouping:
            if pos == current:
                return True
            current += size
            if current > pos:
                return False
        return False

    def _tokens_to_events(
        self,
        section: Section,
        token_stream: TokenStream,
        note_pool: list[int],
        pedal_note: int,
        rng: Random,
    ) -> None:
        """Convert token stream to MIDI events.

        Args:
            section: Section to add events to
            token_stream: Token stream to convert
            note_pool: Available notes
            pedal_note: Pedal/root note
            rng: Random generator
        """
        last_note = pedal_note

        for token_event in token_stream:
            if token_event.token == Token.REST:
                continue

            # Determine MIDI note
            if token_event.token == Token.PEDAL:
                midi_note = pedal_note
            elif token_event.token == Token.FRETTED:
                # Pick from pool, avoid repeating
                available = [n for n in note_pool if n != last_note]
                if not available:
                    available = note_pool
                midi_note = rng.choice(available)
            elif token_event.token == Token.HIGH:
                # Pick higher note
                higher = [n for n in note_pool if n > last_note]
                midi_note = rng.choice(higher) if higher else max(note_pool)
            elif token_event.token == Token.DEAD:
                midi_note = pedal_note  # Dead note on pedal
            else:
                continue

            last_note = midi_note

            # Determine velocity
            base_velocity = 100
            if token_event.accent:
                base_velocity = 120
            velocity = base_velocity + rng.randint(-5, 5)
            velocity = max(60, min(127, velocity))

            # Build tags
            tags = set()
            if token_event.token == Token.DEAD:
                tags.add("dead")

            # Create event for left guitar
            event_l = Event(
                bar=token_event.bar,
                step=token_event.step,
                dur_steps=token_event.duration,
                track="gtr_od_l",
                event_type=EventType.NOTE,
                midi_note=midi_note,
                velocity=velocity,
                channel=0,
                tags=tags,
            )
            section.add_event(event_l)

            # Create event for right guitar (doubled)
            event_r = event_l.clone(track="gtr_od_r", channel=1)
            section.add_event(event_r)

    def _apply_palm_mutes(
        self,
        section: Section,
        probability: float,
        rng: Random,
    ) -> None:
        """Apply palm mute tags to non-accented notes.

        Args:
            section: Section to modify
            probability: Mute probability for eligible notes
            rng: Random generator
        """
        for event in section.events:
            if event.track.startswith("gtr_od"):
                if "accent" not in event.tags and "dead" not in event.tags:
                    if rng.random() < probability:
                        event.tags.add("muted")

    def _add_bass_track(self, section: Section, root_note: int) -> None:
        """Add bass track following guitar rhythm EXACTLY.

        Bass plays on EVERY guitar hit - this is the core "locked" behavior.
        Guitar and bass share the same rhythm pattern.

        Args:
            section: Section to modify
            root_note: Root MIDI note for bass
        """
        # Bass plays the same root note (or octave down if needed)
        bass_note = root_note

        # Get ALL guitar events - bass follows EVERY hit
        gtr_events = [e for e in section.events if e.track == "gtr_od_l"]

        for gtr_event in gtr_events:
            # Bass plays on EVERY guitar hit - locked rhythm
            bass_event = Event(
                bar=gtr_event.bar,
                step=gtr_event.step,
                dur_steps=gtr_event.dur_steps,
                track="bass",
                event_type=EventType.NOTE,
                midi_note=bass_note,
                velocity=gtr_event.velocity,
                channel=2,
                tags=gtr_event.tags.copy(),
            )
            section.add_event(bass_event)

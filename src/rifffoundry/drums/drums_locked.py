"""Drums Locked to Riff Generator.

Generates drum patterns that reinforce guitar riff accents and rhythms.
Kick follows guitar onsets, snare provides backbeat, cymbals add texture.
Supports multiple drum styles: standard, half_time, double_time, syncopated, blast.

Can optionally sample kick patterns from imported drum pattern library.
"""

from random import Random
from dataclasses import dataclass
from typing import TYPE_CHECKING

from rifffoundry.core.models import Event, Section, EventType
from rifffoundry.utils.music_theory import GM_DRUM_MAP

if TYPE_CHECKING:
    from rifffoundry.core.models import Preset
    from rifffoundry.drums.patterns import DrumPattern, DrumStyle


@dataclass
class DrumConfig:
    """Configuration for drum generation.

    Attributes:
        style: Drum style (standard, half_time, double_time, syncopated, blast)
        kick_follow_probability: Probability kick follows guitar hits (0.95 = locked)
        snare_on_2_4: Snare on beats 2 & 4 (True) or 1 & 3 (False)
        half_time: Use half-time snare (snare on 3 only)
        double_time: Double-time snare pattern
        cymbal_density: Cymbal hit density (0.0 to 1.0)
        ghost_probability: Ghost note probability
        max_ghost_run: Maximum consecutive ghost notes
        max_cymbal_run: Maximum same cymbal in a row
        fill_probability: Probability of fill at phrase end
        china_probability: Probability to use china cymbal for accents
        use_pattern_library: Use imported drum patterns when available
        library_blend: How much to blend library patterns (0.0 = ignore, 1.0 = use only library)
    """

    style: str = "standard"
    kick_follow_probability: float = 0.95  # High = locked to guitar rhythm
    snare_on_2_4: bool = True
    half_time: bool = False
    double_time: bool = False
    cymbal_density: float = 0.5
    ghost_probability: float = 0.3
    max_ghost_run: int = 2
    max_cymbal_run: int = 3
    fill_probability: float = 0.3
    china_probability: float = 0.2
    use_pattern_library: bool = True
    library_blend: float = 0.5

    @classmethod
    def from_preset(cls, preset: "Preset") -> "DrumConfig":
        """Create drum config from a preset.

        Args:
            preset: Preset containing drum configuration

        Returns:
            DrumConfig configured for the preset's style
        """
        style = getattr(preset, "drum_style", "standard")
        kick_follow = getattr(preset, "drum_kick_follow", 0.8)
        cymbal_density = getattr(preset, "drum_cymbal_density", 0.5)
        ghost_prob = getattr(preset, "drum_ghost_probability", 0.3)
        fill_prob = getattr(preset, "drum_fill_probability", 0.3)

        # Apply style-specific settings
        if style == "half_time":
            return cls(
                style=style,
                kick_follow_probability=kick_follow,
                snare_on_2_4=False,
                half_time=True,
                double_time=False,
                cymbal_density=cymbal_density,
                ghost_probability=ghost_prob,
                max_ghost_run=3,  # More ghost runs for groove
                fill_probability=fill_prob,
                china_probability=0.1,
            )
        elif style == "double_time":
            return cls(
                style=style,
                kick_follow_probability=kick_follow,
                snare_on_2_4=True,
                half_time=False,
                double_time=True,
                cymbal_density=cymbal_density,
                ghost_probability=ghost_prob * 0.5,  # Fewer ghosts at speed
                max_ghost_run=1,
                fill_probability=fill_prob,
                china_probability=0.3,  # More aggressive
            )
        elif style == "syncopated":
            return cls(
                style=style,
                kick_follow_probability=kick_follow,
                snare_on_2_4=True,
                half_time=False,
                double_time=False,
                cymbal_density=cymbal_density * 0.7,  # Sparser cymbals
                ghost_probability=ghost_prob,
                max_ghost_run=2,
                max_cymbal_run=2,  # More cymbal variety
                fill_probability=fill_prob,
                china_probability=0.25,
            )
        elif style == "blast":
            return cls(
                style=style,
                kick_follow_probability=0.95,  # Kick on almost everything
                snare_on_2_4=True,
                half_time=False,
                double_time=True,
                cymbal_density=0.9,  # Constant cymbal
                ghost_probability=0.0,  # No ghosts in blast
                max_ghost_run=0,
                fill_probability=fill_prob * 0.5,  # Fewer fills
                china_probability=0.4,
            )
        else:  # standard
            return cls(
                style="standard",
                kick_follow_probability=kick_follow,
                snare_on_2_4=True,
                half_time=False,
                double_time=False,
                cymbal_density=cymbal_density,
                ghost_probability=ghost_prob,
                fill_probability=fill_prob,
            )


class DrumsLockedGenerator:
    """Generate drums that lock to guitar riff.

    Creates drum patterns where:
    - Kick reinforces guitar accents/onsets
    - Snare provides backbeat (configurable style)
    - Hi-hat/ride/china provides pulse
    - Occasional fills at phrase boundaries

    Supports styles: standard, half_time, double_time, syncopated, blast
    """

    def __init__(self, config: DrumConfig | None = None):
        """Initialize with config.

        Args:
            config: Drum generation config
        """
        self.config = config or DrumConfig()

    def set_config(self, config: DrumConfig) -> None:
        """Update the drum configuration.

        Args:
            config: New drum configuration
        """
        self.config = config

    @classmethod
    def from_preset(cls, preset: "Preset") -> "DrumsLockedGenerator":
        """Create generator configured for a preset.

        Args:
            preset: Preset with drum configuration

        Returns:
            Configured DrumsLockedGenerator
        """
        config = DrumConfig.from_preset(preset)
        return cls(config)

    def generate(
        self,
        section: Section,
        rng: Random,
    ) -> list[Event]:
        """Generate drum events for a section.

        Args:
            section: Section with guitar events to lock to
            rng: Seeded random generator

        Returns:
            List of drum events
        """
        events = []

        # Extract ALL guitar onset positions (kick locks to these)
        guitar_onsets = self._get_guitar_onsets(section)

        # Extract accent positions (for cymbal emphasis)
        guitar_accents = self._get_guitar_accents(section)

        # Generate each drum component
        # KICK follows ALL guitar onsets - this is the core "locked" behavior
        events.extend(self._generate_kick(section, guitar_onsets, rng))
        events.extend(self._generate_snare(section, rng))
        events.extend(self._generate_cymbals(section, guitar_accents, rng))
        events.extend(self._generate_ghosts(section, rng))
        events.extend(self._generate_fills(section, rng))

        return events

    def add_to_section(self, section: Section, rng: Random) -> None:
        """Add drum events directly to section.

        Args:
            section: Section to add drums to
            rng: Random generator
        """
        drum_events = self.generate(section, rng)
        for event in drum_events:
            section.add_event(event)

    def _get_guitar_onsets(self, section: Section) -> set[tuple[int, int]]:
        """Extract guitar onset positions that produce sound.

        Returns set of (bar, step) for guitar note events.
        EXCLUDES dead notes since they're silent in MIDI export.
        """
        onsets = set()
        for event in section.events:
            if event.track.startswith("gtr_od") and event.event_type == EventType.NOTE:
                # Skip dead notes - they don't produce sound in MIDI
                if "dead" not in event.tags:
                    onsets.add((event.bar, event.step))
        return onsets

    def _get_guitar_accents(self, section: Section) -> set[tuple[int, int]]:
        """Extract guitar ACCENT positions only.

        Returns set of (bar, step) for accented guitar events.
        EXCLUDES dead notes since they're silent in MIDI export.
        """
        accents = set()
        for event in section.events:
            if event.track.startswith("gtr_od"):
                # Skip dead notes - they don't produce sound in MIDI
                if "dead" in event.tags:
                    continue
                if "accent" in event.tags or (event.velocity and event.velocity >= 110):
                    accents.add((event.bar, event.step))
        return accents

    def _generate_kick(
        self,
        section: Section,
        guitar_onsets: set[tuple[int, int]],
        rng: Random,
    ) -> list[Event]:
        """Generate kick drum pattern matching guitar rhythm shape.

        In djent/metal, kick follows the RHYTHMIC PATTERN of the guitar,
        not every single note. The kick creates the foundational groove
        by hitting on:
        1. All accented notes (the emphasized beats)
        2. Downbeats where guitar plays (quarter note pulse)
        3. Selected syncopated positions (matching guitar rhythm shape)

        Target: 4-8 kicks per bar for tight djent feel, not 10+ overwhelming kicks.

        Args:
            section: Section context
            guitar_onsets: ALL guitar note positions (bar, step)
            rng: Random generator

        Returns:
            List of kick events
        """
        events = []
        kick_note = GM_DRUM_MAP["kick"]
        kick_positions = set()

        # Get guitar ACCENTS (the main hits that kick should lock to)
        guitar_accents = self._get_guitar_accents(section)

        # Downbeat positions (quarter note pulse)
        downbeats = {0, 4, 8, 12}
        # Strong offbeat positions (syncopation points)
        syncopation_points = {2, 6, 10, 14}

        # 1. Primary: ALL accents get kicks
        for bar, step in guitar_accents:
            kick_positions.add((bar, step))

        # 2. Guitar notes on downbeats get kicks (foundational groove)
        for bar, step in guitar_onsets:
            if step in downbeats:
                kick_positions.add((bar, step))

        # 3. Add syncopated kicks where guitar plays (creates djent feel)
        # Only add these with moderate probability to not overwhelm
        synco_probability = 0.6
        for bar, step in guitar_onsets:
            if step in syncopation_points and (bar, step) not in kick_positions:
                if rng.random() < synco_probability:
                    kick_positions.add((bar, step))

        # 4. If still need more kicks to fill out the groove, add some 8th note positions
        # Target: 4-8 kicks per bar
        target_kicks_per_bar = 4 + rng.randint(0, 4)
        current_kicks_per_bar = len(kick_positions) / max(1, section.bars)

        if current_kicks_per_bar < target_kicks_per_bar:
            # Add kicks on 8th note positions (steps divisible by 2)
            eighth_positions = {0, 2, 4, 6, 8, 10, 12, 14}
            candidates = [(b, s) for b, s in guitar_onsets
                          if s in eighth_positions and (b, s) not in kick_positions]
            rng.shuffle(candidates)

            need_more = int(target_kicks_per_bar * section.bars - len(kick_positions))
            for bar, step in candidates[:need_more]:
                kick_positions.add((bar, step))

        # Create kick events
        for bar, step in kick_positions:
            # Accent kicks are louder
            is_accent = (bar, step) in guitar_accents
            is_downbeat = step in downbeats
            base_velocity = 115 if is_accent else (105 if is_downbeat else 95)
            velocity = base_velocity + rng.randint(-5, 10)
            events.append(
                Event(
                    bar=bar,
                    step=step,
                    dur_steps=1,
                    track="drums",
                    event_type=EventType.NOTE,
                    midi_note=kick_note,
                    velocity=max(85, min(127, velocity)),
                    channel=9,
                )
            )

        return events

    def _get_library_kick_pattern(
        self,
        section: Section,
        rng: Random,
    ) -> list[int] | None:
        """Get a kick pattern from the drum library.

        Args:
            section: Section context (for style matching)
            rng: Random generator for selection

        Returns:
            Kick grid pattern or None if library is empty
        """
        try:
            from rifffoundry.drums.library import get_drum_library_manager
            from rifffoundry.drums.patterns import DrumStyle

            manager = get_drum_library_manager()

            # Map config style to DrumStyle enum
            style_map = {
                "standard": DrumStyle.STANDARD,
                "half_time": DrumStyle.HALF_TIME,
                "double_time": DrumStyle.DOUBLE_TIME,
                "blast": DrumStyle.BLAST,
                "syncopated": DrumStyle.SYNCOPATED,
            }
            target_style = style_map.get(self.config.style)

            # Try to get patterns matching style first
            kick_patterns = manager.get_kick_patterns(target_style)

            # Fall back to all patterns if none match style
            if not kick_patterns:
                kick_patterns = manager.get_kick_patterns(None)

            if kick_patterns:
                return rng.choice(kick_patterns)

        except Exception:
            # Library not available or error - fall back to original behavior
            pass

        return None

    def _get_library_snare_pattern(
        self,
        section: Section,
        rng: Random,
    ) -> list[int] | None:
        """Get a snare pattern from the drum library.

        Args:
            section: Section context (for style and time sig matching)
            rng: Random generator for selection

        Returns:
            Snare grid pattern or None if library is empty
        """
        try:
            from rifffoundry.drums.library import get_drum_library_manager
            from rifffoundry.drums.patterns import DrumStyle

            manager = get_drum_library_manager()

            # Map config style to DrumStyle enum
            style_map = {
                "standard": DrumStyle.STANDARD,
                "half_time": DrumStyle.HALF_TIME,
                "double_time": DrumStyle.DOUBLE_TIME,
                "blast": DrumStyle.BLAST,
                "syncopated": DrumStyle.SYNCOPATED,
            }
            target_style = style_map.get(self.config.style)

            # Try to get patterns matching time signature first
            matching_grooves = manager.get_grooves_by_time_sig(section.time_sig, target_style)
            if matching_grooves:
                pattern = rng.choice(matching_grooves)
                if pattern.snare_grid:
                    return pattern.snare_grid

            # Fall back to style-matched patterns
            snare_patterns = manager.get_snare_patterns(target_style)

            # Fall back to all patterns if none match style
            if not snare_patterns:
                snare_patterns = manager.get_snare_patterns(None)

            if snare_patterns:
                return rng.choice(snare_patterns)

        except Exception:
            # Library not available or error - fall back to procedural
            pass

        return None

    def _get_library_hihat_pattern(
        self,
        section: Section,
        rng: Random,
    ) -> list[int] | None:
        """Get a hi-hat pattern from the drum library.

        Args:
            section: Section context (for style and time sig matching)
            rng: Random generator for selection

        Returns:
            Hi-hat grid pattern or None if library is empty
        """
        try:
            from rifffoundry.drums.library import get_drum_library_manager
            from rifffoundry.drums.patterns import DrumStyle

            manager = get_drum_library_manager()

            # Map config style to DrumStyle enum
            style_map = {
                "standard": DrumStyle.STANDARD,
                "half_time": DrumStyle.HALF_TIME,
                "double_time": DrumStyle.DOUBLE_TIME,
                "blast": DrumStyle.BLAST,
                "syncopated": DrumStyle.SYNCOPATED,
            }
            target_style = style_map.get(self.config.style)

            # Try to get patterns matching time signature first
            matching_grooves = manager.get_grooves_by_time_sig(section.time_sig, target_style)
            if matching_grooves:
                pattern = rng.choice(matching_grooves)
                if pattern.hihat_grid:
                    return pattern.hihat_grid

            # Fall back to style-matched patterns
            hihat_patterns = manager.get_hihat_patterns(target_style)

            # Fall back to all patterns if none match style
            if not hihat_patterns:
                hihat_patterns = manager.get_hihat_patterns(None)

            if hihat_patterns:
                return rng.choice(hihat_patterns)

        except Exception:
            # Library not available or error - fall back to procedural
            pass

        return None

    def _generate_snare(self, section: Section, rng: Random) -> list[Event]:
        """Generate snare pattern.

        Supports:
        - Library-based patterns (when available and library_blend is high)
        - Standard backbeat (2 & 4)
        - Half-time (3 only)
        - Double-time (every beat with upbeat accents)
        - Blast (every 8th or 16th)
        """
        events = []
        snare_note = GM_DRUM_MAP["snare"]
        steps_per_beat = section.steps_per_beat

        # Try to use library pattern if enabled and blend is high enough
        if self.config.use_pattern_library and self.config.library_blend > 0.3:
            library_snare = self._get_library_snare_pattern(section, rng)
            if library_snare:
                return self._apply_library_snare(section, library_snare, rng)

        for bar in range(1, section.bars + 1):
            if self.config.style == "blast":
                # Blast beat: snare on every 8th note (every 2 steps in 16th grid)
                for step in range(0, section.steps_per_bar, 2):
                    velocity = 115 + rng.randint(-5, 5)
                    events.append(
                        Event(
                            bar=bar,
                            step=step,
                            dur_steps=1,
                            track="drums",
                            event_type=EventType.NOTE,
                            midi_note=snare_note,
                            velocity=max(100, min(127, velocity)),
                            channel=9,
                        )
                    )
            elif self.config.double_time:
                # Double-time: snare on every beat, with upbeat variations
                for beat in range(1, section.time_sig[0] + 1):
                    step = (beat - 1) * steps_per_beat
                    velocity = 110 + rng.randint(-5, 10)
                    events.append(
                        Event(
                            bar=bar,
                            step=step,
                            dur_steps=1,
                            track="drums",
                            event_type=EventType.NOTE,
                            midi_note=snare_note,
                            velocity=max(90, min(127, velocity)),
                            channel=9,
                        )
                    )
                    # Add upbeat snares on some beats
                    if rng.random() < 0.4:
                        upbeat_step = step + steps_per_beat // 2
                        if upbeat_step < section.steps_per_bar:
                            velocity = 90 + rng.randint(-5, 10)
                            events.append(
                                Event(
                                    bar=bar,
                                    step=upbeat_step,
                                    dur_steps=1,
                                    track="drums",
                                    event_type=EventType.NOTE,
                                    midi_note=snare_note,
                                    velocity=max(70, min(110, velocity)),
                                    channel=9,
                                )
                            )
            elif self.config.half_time:
                # Snare on beat 3 only (half-time feel)
                snare_beats = [3]
                for beat in snare_beats:
                    if beat <= section.time_sig[0]:
                        step = (beat - 1) * steps_per_beat
                        velocity = 115 + rng.randint(-5, 10)
                        events.append(
                            Event(
                                bar=bar,
                                step=step,
                                dur_steps=1,
                                track="drums",
                                event_type=EventType.NOTE,
                                midi_note=snare_note,
                                velocity=max(95, min(127, velocity)),
                                channel=9,
                            )
                        )
            elif self.config.snare_on_2_4:
                # Standard backbeat
                snare_beats = [2, 4]
                for beat in snare_beats:
                    if beat <= section.time_sig[0]:
                        step = (beat - 1) * steps_per_beat
                        velocity = 110 + rng.randint(-5, 10)
                        events.append(
                            Event(
                                bar=bar,
                                step=step,
                                dur_steps=1,
                                track="drums",
                                event_type=EventType.NOTE,
                                midi_note=snare_note,
                                velocity=max(90, min(127, velocity)),
                                channel=9,
                            )
                        )
            else:
                # Inverted: 1 & 3
                snare_beats = [1, 3]
                for beat in snare_beats:
                    if beat <= section.time_sig[0]:
                        step = (beat - 1) * steps_per_beat
                        velocity = 110 + rng.randint(-5, 10)
                        events.append(
                            Event(
                                bar=bar,
                                step=step,
                                dur_steps=1,
                                track="drums",
                                event_type=EventType.NOTE,
                                midi_note=snare_note,
                                velocity=max(90, min(127, velocity)),
                                channel=9,
                            )
                        )

        return events

    def _apply_library_snare(
        self,
        section: Section,
        snare_grid: list[int],
        rng: Random,
    ) -> list[Event]:
        """Apply a library snare pattern to the section.

        Args:
            section: Section context
            snare_grid: Snare grid pattern from library (1=hit, 2=ghost, 0=rest)
            rng: Random generator for velocity variation

        Returns:
            List of snare events
        """
        events = []
        snare_note = GM_DRUM_MAP["snare"]
        steps_per_bar = section.steps_per_bar
        pattern_length = len(snare_grid)

        for bar in range(1, section.bars + 1):
            for step in range(steps_per_bar):
                # Map section step to pattern step (loop pattern if shorter)
                pattern_step = step % pattern_length
                hit_type = snare_grid[pattern_step] if pattern_step < pattern_length else 0

                if hit_type > 0:
                    # hit_type 1 = normal, 2 = ghost
                    is_ghost = (hit_type == 2)
                    base_velocity = 45 if is_ghost else 110
                    velocity = base_velocity + rng.randint(-5, 10)

                    events.append(
                        Event(
                            bar=bar,
                            step=step,
                            dur_steps=1,
                            track="drums",
                            event_type=EventType.NOTE,
                            midi_note=snare_note,
                            velocity=max(30 if is_ghost else 90, min(127, velocity)),
                            channel=9,
                            tags={"ghost"} if is_ghost else set(),
                        )
                    )

        return events

    def _generate_cymbals(
        self,
        section: Section,
        guitar_accents: set[tuple[int, int]],
        rng: Random,
    ) -> list[Event]:
        """Generate cymbal pattern (hi-hat, ride, china).

        Style-specific patterns:
        - Library-based patterns (when available and library_blend is high)
        - standard: Hi-hat with occasional ride
        - half_time: More ride, open hats on accents
        - double_time: Constant hi-hat 8ths
        - syncopated: China on accents, sparse hi-hat
        - blast: Constant cymbal wash

        Args:
            section: Section context
            guitar_accents: Accented guitar positions for china emphasis
            rng: Random generator
        """
        events = []
        steps_per_beat = section.steps_per_beat

        # Cymbal options
        hi_hat_closed = GM_DRUM_MAP["hi_hat_closed"]
        hi_hat_open = GM_DRUM_MAP["hi_hat_open"]
        ride = GM_DRUM_MAP["ride"]
        ride_bell = GM_DRUM_MAP["ride_bell"]
        china = GM_DRUM_MAP["china"]

        # Try to use library pattern if enabled and blend is high enough
        if self.config.use_pattern_library and self.config.library_blend > 0.3:
            library_hihat = self._get_library_hihat_pattern(section, rng)
            if library_hihat:
                return self._apply_library_hihat(section, library_hihat, guitar_accents, rng)

        current_cymbal = hi_hat_closed
        cymbal_run = 0

        for bar in range(1, section.bars + 1):
            for beat in range(section.time_sig[0]):
                step = beat * steps_per_beat

                # Style-specific cymbal choices
                if self.config.style == "blast":
                    # Blast: constant ride or china
                    cymbal = china if rng.random() < self.config.china_probability else ride
                    for sub_step in range(0, steps_per_beat, 2):
                        actual_step = step + sub_step
                        if actual_step < section.steps_per_bar:
                            velocity = 95 + rng.randint(-5, 5)
                            events.append(
                                Event(
                                    bar=bar,
                                    step=actual_step,
                                    dur_steps=1,
                                    track="drums",
                                    event_type=EventType.NOTE,
                                    midi_note=cymbal,
                                    velocity=max(80, min(115, velocity)),
                                    channel=9,
                                )
                            )
                elif self.config.style == "syncopated":
                    # Syncopated: china on guitar accents, sparse hi-hat otherwise
                    if (bar, step) in guitar_accents:
                        if rng.random() < self.config.china_probability:
                            velocity = 100 + rng.randint(-5, 10)
                            events.append(
                                Event(
                                    bar=bar,
                                    step=step,
                                    dur_steps=1,
                                    track="drums",
                                    event_type=EventType.NOTE,
                                    midi_note=china,
                                    velocity=max(85, min(120, velocity)),
                                    channel=9,
                                )
                            )
                    elif rng.random() < self.config.cymbal_density * 0.6:
                        velocity = 75 + rng.randint(-10, 10)
                        events.append(
                            Event(
                                bar=bar,
                                step=step,
                                dur_steps=1,
                                track="drums",
                                event_type=EventType.NOTE,
                                midi_note=hi_hat_closed,
                                velocity=max(55, min(95, velocity)),
                                channel=9,
                            )
                        )
                elif self.config.style == "half_time":
                    # Half-time: more ride, open hat on snare beat
                    if beat == 2:  # Beat 3 (snare)
                        velocity = 90 + rng.randint(-5, 10)
                        events.append(
                            Event(
                                bar=bar,
                                step=step,
                                dur_steps=1,
                                track="drums",
                                event_type=EventType.NOTE,
                                midi_note=hi_hat_open,
                                velocity=max(75, min(110, velocity)),
                                channel=9,
                            )
                        )
                    elif rng.random() < self.config.cymbal_density + 0.2:
                        # Prefer ride for half-time groove
                        cymbal = ride if rng.random() < 0.6 else hi_hat_closed
                        velocity = 80 + rng.randint(-10, 10)
                        events.append(
                            Event(
                                bar=bar,
                                step=step,
                                dur_steps=1,
                                track="drums",
                                event_type=EventType.NOTE,
                                midi_note=cymbal,
                                velocity=max(60, min(100, velocity)),
                                channel=9,
                            )
                        )
                elif self.config.style == "double_time":
                    # Double-time: constant 8th notes
                    for sub_step in [0, steps_per_beat // 2]:
                        actual_step = step + sub_step
                        if actual_step < section.steps_per_bar:
                            cymbal = hi_hat_closed
                            if sub_step == 0 and rng.random() < 0.15:
                                cymbal = ride_bell
                            velocity = 85 + rng.randint(-10, 10)
                            events.append(
                                Event(
                                    bar=bar,
                                    step=actual_step,
                                    dur_steps=1,
                                    track="drums",
                                    event_type=EventType.NOTE,
                                    midi_note=cymbal,
                                    velocity=max(65, min(105, velocity)),
                                    channel=9,
                                )
                            )
                else:
                    # Standard: hi-hat with occasional switches
                    if rng.random() < self.config.cymbal_density + 0.3:
                        cymbal_run += 1
                        if cymbal_run >= self.config.max_cymbal_run:
                            if current_cymbal == hi_hat_closed:
                                current_cymbal = rng.choice([ride, hi_hat_open])
                            else:
                                current_cymbal = hi_hat_closed
                            cymbal_run = 0

                        velocity = 85 + rng.randint(-10, 10)
                        events.append(
                            Event(
                                bar=bar,
                                step=step,
                                dur_steps=1,
                                track="drums",
                                event_type=EventType.NOTE,
                                midi_note=current_cymbal,
                                velocity=max(60, min(110, velocity)),
                                channel=9,
                            )
                        )

                    # Upbeat hi-hats for standard style
                    half_step = step + steps_per_beat // 2
                    if half_step < section.steps_per_bar:
                        if rng.random() < self.config.cymbal_density:
                            velocity = 70 + rng.randint(-10, 10)
                            events.append(
                                Event(
                                    bar=bar,
                                    step=half_step,
                                    dur_steps=1,
                                    track="drums",
                                    event_type=EventType.NOTE,
                                    midi_note=hi_hat_closed,
                                    velocity=max(50, min(90, velocity)),
                                    channel=9,
                                )
                            )

        return events

    def _apply_library_hihat(
        self,
        section: Section,
        hihat_grid: list[int],
        guitar_accents: set[tuple[int, int]],
        rng: Random,
    ) -> list[Event]:
        """Apply a library hi-hat pattern to the section.

        Uses the library pattern as a base and adds china/crash on accents.

        Args:
            section: Section context
            hihat_grid: Hi-hat grid pattern from library (1=hit, 0=rest)
            guitar_accents: Accented guitar positions for china emphasis
            rng: Random generator for velocity variation

        Returns:
            List of cymbal events
        """
        events = []
        hi_hat_closed = GM_DRUM_MAP["hi_hat_closed"]
        hi_hat_open = GM_DRUM_MAP["hi_hat_open"]
        china = GM_DRUM_MAP["china"]
        ride = GM_DRUM_MAP["ride"]

        steps_per_bar = section.steps_per_bar
        pattern_length = len(hihat_grid)

        for bar in range(1, section.bars + 1):
            for step in range(steps_per_bar):
                # Check for guitar accent - use china for emphasis
                if (bar, step) in guitar_accents:
                    if rng.random() < self.config.china_probability:
                        velocity = 100 + rng.randint(-5, 10)
                        events.append(
                            Event(
                                bar=bar,
                                step=step,
                                dur_steps=1,
                                track="drums",
                                event_type=EventType.NOTE,
                                midi_note=china,
                                velocity=max(85, min(120, velocity)),
                                channel=9,
                            )
                        )
                        continue  # Don't also add hi-hat on accent

                # Map section step to pattern step (loop pattern if shorter)
                pattern_step = step % pattern_length
                has_hit = hihat_grid[pattern_step] if pattern_step < pattern_length else 0

                if has_hit:
                    # Occasionally vary the cymbal (10% ride, 5% open hi-hat)
                    cymbal = hi_hat_closed
                    rand = rng.random()
                    if rand < 0.05:
                        cymbal = hi_hat_open
                    elif rand < 0.15:
                        cymbal = ride

                    # Stronger hits on downbeats
                    is_downbeat = step % 4 == 0
                    base_velocity = 90 if is_downbeat else 75
                    velocity = base_velocity + rng.randint(-10, 10)

                    events.append(
                        Event(
                            bar=bar,
                            step=step,
                            dur_steps=1,
                            track="drums",
                            event_type=EventType.NOTE,
                            midi_note=cymbal,
                            velocity=max(55, min(110, velocity)),
                            channel=9,
                        )
                    )

        return events

    def _generate_ghosts(self, section: Section, rng: Random) -> list[Event]:
        """Generate ghost snare notes.

        Quiet snare hits between main snares for groove.
        """
        events = []
        snare_note = GM_DRUM_MAP["snare"]
        steps_per_beat = section.steps_per_beat
        ghost_run = 0

        for bar in range(1, section.bars + 1):
            for beat in range(section.time_sig[0]):
                # Skip main snare positions
                if self.config.half_time:
                    if beat == 2:  # Beat 3 has snare
                        continue
                elif self.config.snare_on_2_4:
                    if beat in [1, 3]:  # Beats 2 & 4 have snare
                        continue
                else:
                    if beat in [0, 2]:
                        continue

                # Check for ghost note
                if rng.random() < self.config.ghost_probability and ghost_run < self.config.max_ghost_run:
                    step = beat * steps_per_beat + steps_per_beat // 2
                    if step < section.steps_per_bar:
                        ghost_run += 1
                        velocity = 40 + rng.randint(-5, 10)
                        events.append(
                            Event(
                                bar=bar,
                                step=step,
                                dur_steps=1,
                                track="drums",
                                event_type=EventType.NOTE,
                                midi_note=snare_note,
                                velocity=max(30, min(60, velocity)),
                                channel=9,
                                tags={"ghost"},
                            )
                        )
                else:
                    ghost_run = 0

        return events

    def _generate_fills(self, section: Section, rng: Random) -> list[Event]:
        """Generate drum fills at phrase boundaries.

        Simple fills at the end of every 4 bars or at section end.
        Can use fills from the drum pattern library if available.
        """
        events = []

        # Determine fill positions (every 4 bars, end of section)
        fill_bars = []
        for bar in range(4, section.bars + 1, 4):
            if rng.random() < self.config.fill_probability:
                fill_bars.append(bar)

        # Always consider fill at section end
        if section.bars not in fill_bars and rng.random() < self.config.fill_probability + 0.3:
            fill_bars.append(section.bars)

        for bar in fill_bars:
            # Try library fill first if enabled
            library_fill_events = None
            if self.config.use_pattern_library and self.config.library_blend > 0.3:
                library_fill_events = self._get_library_fill(section, bar, rng)

            if library_fill_events:
                events.extend(library_fill_events)
            else:
                fill_events = self._create_fill(section, bar, rng)
                events.extend(fill_events)

        return events

    def _get_library_fill(
        self,
        section: Section,
        bar: int,
        rng: Random,
    ) -> list[Event] | None:
        """Get a fill from the drum pattern library.

        Args:
            section: Section context
            bar: Bar to place fill
            rng: Random generator

        Returns:
            List of fill events or None
        """
        try:
            from rifffoundry.drums.library import get_drum_library_manager
            from rifffoundry.drums.patterns import DrumElement

            manager = get_drum_library_manager()
            fills = manager.get_fills()

            if not fills:
                return None

            # Pick a random fill
            fill_pattern = rng.choice(fills)

            # Convert pattern hits to events, placing in target bar
            events = []
            steps_per_bar = section.steps_per_bar

            # Map DrumElement to MIDI notes
            # NOTE: KICK is excluded from fills - kick must only play at guitar
            # positions to maintain the "locked" behavior
            element_to_midi = {
                # DrumElement.KICK excluded - kick only at guitar positions
                DrumElement.SNARE: GM_DRUM_MAP["snare"],
                DrumElement.HI_HAT: GM_DRUM_MAP["hi_hat_closed"],
                DrumElement.TOM_HIGH: GM_DRUM_MAP["tom_high"],
                DrumElement.TOM_MID: GM_DRUM_MAP["tom_mid"],
                DrumElement.TOM_LOW: GM_DRUM_MAP["tom_low"],
                DrumElement.CRASH: GM_DRUM_MAP["crash"],
                DrumElement.CHINA: GM_DRUM_MAP["china"],
                DrumElement.RIDE: GM_DRUM_MAP["ride"],
            }

            # Only use the last bar of the fill pattern (or adjust to fit)
            for hit in fill_pattern.hits:
                # Map hit step to target bar (use last bar's worth of hits)
                if hit.step >= fill_pattern.steps - steps_per_bar:
                    target_step = hit.step - (fill_pattern.steps - steps_per_bar)
                    midi_note = element_to_midi.get(hit.element)

                    if midi_note and target_step < steps_per_bar:
                        events.append(
                            Event(
                                bar=bar,
                                step=target_step,
                                dur_steps=1,
                                track="drums",
                                event_type=EventType.NOTE,
                                midi_note=midi_note,
                                velocity=hit.velocity,
                                channel=9,
                                tags={"fill"},
                            )
                        )

            # Add crash on next downbeat if not end of section
            if bar < section.bars:
                events.append(
                    Event(
                        bar=bar + 1,
                        step=0,
                        dur_steps=1,
                        track="drums",
                        event_type=EventType.NOTE,
                        midi_note=GM_DRUM_MAP["crash"],
                        velocity=115,
                        channel=9,
                    )
                )

            return events if events else None

        except Exception:
            return None

    def _create_fill(
        self,
        section: Section,
        bar: int,
        rng: Random,
    ) -> list[Event]:
        """Create a drum fill.

        Args:
            section: Section context
            bar: Bar number for fill
            rng: Random generator

        Returns:
            List of fill events
        """
        events = []
        steps_per_beat = section.steps_per_beat

        # Fill patterns (relative to last beat)
        # NOTE: No kick in fills - kick must only play at guitar positions
        # to maintain the "locked" behavior
        fill_patterns = [
            # Simple snare run
            [(0, "snare"), (1, "snare"), (2, "snare"), (3, "snare")],
            # Snare-tom combo
            [(0, "snare"), (1, "tom_high"), (2, "tom_mid"), (3, "tom_low")],
            # Quick snare burst
            [(1, "snare"), (2, "snare"), (3, "snare")],
            # Tom roll down
            [(0, "tom_high"), (1, "tom_mid"), (2, "tom_low"), (3, "tom_low")],
            # Snare flam
            [(0, "snare"), (1, "snare"), (3, "snare")],
        ]

        pattern = rng.choice(fill_patterns)
        last_beat_start = (section.time_sig[0] - 1) * steps_per_beat

        for offset, drum in pattern:
            step = last_beat_start + offset
            if step < section.steps_per_bar:
                drum_note = GM_DRUM_MAP.get(drum, GM_DRUM_MAP["snare"])
                velocity = 105 + rng.randint(-5, 15)
                events.append(
                    Event(
                        bar=bar,
                        step=step,
                        dur_steps=1,
                        track="drums",
                        event_type=EventType.NOTE,
                        midi_note=drum_note,
                        velocity=max(80, min(127, velocity)),
                        channel=9,
                        tags={"fill"},
                    )
                )

        # Crash on next downbeat (if not end of section)
        if bar < section.bars:
            crash_note = GM_DRUM_MAP["crash"]
            events.append(
                Event(
                    bar=bar + 1,
                    step=0,
                    dur_steps=1,
                    track="drums",
                    event_type=EventType.NOTE,
                    midi_note=crash_note,
                    velocity=115,
                    channel=9,
                )
            )

        return events

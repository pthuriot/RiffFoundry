"""Core data models for RiffFoundry."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any
from uuid import uuid4


class EventType(str, Enum):
    """Types of musical events."""

    NOTE = "note"
    CC = "cc"
    MARKER = "marker"


class SectionRole(str, Enum):
    """Section roles in song structure."""

    INTRO = "INTRO"
    VERSE = "VERSE"
    PRECHORUS = "PRECHORUS"
    CHORUS = "CHORUS"
    BRIDGE = "BRIDGE"
    BREAKDOWN = "BREAKDOWN"
    OUTRO = "OUTRO"
    RIFF = "RIFF"
    TRANSITION = "TRANSITION"
    OTHER = "OTHER"


@dataclass
class Event:
    """A single musical event on the grid.

    Attributes:
        bar: 1-based bar number
        step: 0-based step within the bar
        dur_steps: Duration in steps
        track: Track name (e.g., "gtr_od_l", "drums", "bass")
        event_type: Type of event (note, cc, marker)
        midi_note: MIDI note number (0-127) or None
        velocity: MIDI velocity (1-127) or None
        channel: MIDI channel (0-15)
        tags: Articulation/modifier tags (e.g., {"muted", "accent"})
    """

    bar: int
    step: int
    dur_steps: int
    track: str
    event_type: EventType = EventType.NOTE
    midi_note: int | None = None
    velocity: int | None = 100
    channel: int = 0
    tags: set[str] = field(default_factory=set)

    def __post_init__(self):
        if isinstance(self.tags, (list, tuple)):
            self.tags = set(self.tags)

    @property
    def is_muted(self) -> bool:
        """Check if event has palm mute."""
        return "muted" in self.tags

    @property
    def is_accented(self) -> bool:
        """Check if event is accented."""
        return "accent" in self.tags

    @property
    def is_dead(self) -> bool:
        """Check if event is a dead note."""
        return "dead" in self.tags

    @property
    def is_stop(self) -> bool:
        """Check if event is a stop/choke."""
        return "stop" in self.tags

    def to_absolute_step(self, steps_per_bar: int) -> int:
        """Convert to absolute step position from song start."""
        return (self.bar - 1) * steps_per_bar + self.step

    def clone(self, **overrides) -> "Event":
        """Create a copy with optional overrides."""
        data = {
            "bar": self.bar,
            "step": self.step,
            "dur_steps": self.dur_steps,
            "track": self.track,
            "event_type": self.event_type,
            "midi_note": self.midi_note,
            "velocity": self.velocity,
            "channel": self.channel,
            "tags": set(self.tags),
        }
        data.update(overrides)
        return Event(**data)


@dataclass
class Track:
    """A track definition with MIDI routing info.

    Attributes:
        name: Track identifier (e.g., "gtr_od_l", "drums")
        channel: MIDI channel (0-15, 9 for drums)
        program: MIDI program number or None
        is_drum: Whether this is a drum track (channel 9)
    """

    name: str
    channel: int = 0
    program: int | None = None
    is_drum: bool = False

    @classmethod
    def guitar_od_left(cls) -> "Track":
        return cls(name="gtr_od_l", channel=0, program=30)  # Distortion Guitar

    @classmethod
    def guitar_od_right(cls) -> "Track":
        return cls(name="gtr_od_r", channel=1, program=30)

    @classmethod
    def bass(cls) -> "Track":
        return cls(name="bass", channel=2, program=34)  # Electric Bass (finger)

    @classmethod
    def drums(cls) -> "Track":
        return cls(name="drums", channel=9, is_drum=True)

    @classmethod
    def default_tracks(cls) -> list["Track"]:
        """Return the default track set for a section."""
        return [cls.guitar_od_left(), cls.guitar_od_right(), cls.bass(), cls.drums()]


@dataclass
class Section:
    """A musical section containing events.

    Attributes:
        section_id: Unique identifier
        role: Section role (VERSE, CHORUS, etc.)
        bars: Number of bars
        time_sig: Time signature as (numerator, denominator)
        steps_per_beat: Grid resolution (4 for 16ths, 3 for triplet 8ths)
        events: List of musical events
        trace: Generator provenance and debug info
    """

    section_id: str
    role: SectionRole
    bars: int
    time_sig: tuple[int, int] = (4, 4)
    steps_per_beat: int = 4  # 4 = 16th notes, 3 = triplet 8ths
    events: list[Event] = field(default_factory=list)
    trace: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if not self.section_id:
            self.section_id = str(uuid4())[:8]

    @property
    def steps_per_bar(self) -> int:
        """Total steps per bar based on time sig and resolution."""
        return self.time_sig[0] * self.steps_per_beat

    @property
    def total_steps(self) -> int:
        """Total steps in this section."""
        return self.bars * self.steps_per_bar

    def events_for_track(self, track_name: str) -> list[Event]:
        """Get all events for a specific track."""
        return [e for e in self.events if e.track == track_name]

    def add_event(self, event: Event) -> None:
        """Add an event to the section."""
        self.events.append(event)

    def clone(self, new_id: bool = True, **overrides) -> "Section":
        """Create a copy with optional overrides."""
        data = {
            "section_id": str(uuid4())[:8] if new_id else self.section_id,
            "role": self.role,
            "bars": self.bars,
            "time_sig": self.time_sig,
            "steps_per_beat": self.steps_per_beat,
            "events": [e.clone() for e in self.events],
            "trace": dict(self.trace),
        }
        data.update(overrides)
        return Section(**data)


@dataclass
class Song:
    """A complete song with multiple sections.

    Attributes:
        song_id: Unique identifier
        name: Song name
        seed: Random seed used for generation (for reproducibility)
        bpm: Tempo in beats per minute
        tuning: Guitar tuning as list of note names (e.g., ["C2", "G2", ...])
        scale_id: Scale identifier (e.g., "chromatic", "phrygian")
        grid_feel: Grid feel ("straight" or "triplet")
        intensity: Overall intensity level (0.0 to 1.0)
        structure_template_id: Template used for generation
        sections: List of sections
        trace: Generator provenance and debug info
    """

    song_id: str
    name: str = "Untitled"
    seed: int = 0
    bpm: int = 140
    tuning: list[str] = field(default_factory=lambda: ["C2", "G2", "C3", "F3", "A3", "D4"])
    scale_id: str = "chromatic"
    grid_feel: str = "straight"
    intensity: float = 0.7
    structure_template_id: str | None = None
    sections: list[Section] = field(default_factory=list)
    trace: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    def __post_init__(self):
        if not self.song_id:
            self.song_id = str(uuid4())[:8]

    @property
    def total_bars(self) -> int:
        """Total bars across all sections."""
        return sum(s.bars for s in self.sections)

    def add_section(self, section: Section) -> None:
        """Add a section to the song."""
        self.sections.append(section)

    def get_all_events(self) -> list[tuple[int, Event]]:
        """Get all events with their section index."""
        result = []
        for i, section in enumerate(self.sections):
            for event in section.events:
                result.append((i, event))
        return result


@dataclass
class Preset:
    """Generation preset containing all rule parameters.

    Attributes:
        preset_id: Unique identifier
        name: Display name
        description: Description of the preset
        category: Category ("builtin", "user", "imported")

        # Rhythm configuration
        grouping_pattern: Rhythmic grouping (e.g., [3, 3, 2])
        accent_policy: How to determine accents ("first_of_group", "downbeats", etc.)
        rest_probability: Probability of inserting rests
        palm_mute_probability: Probability of palm muting non-accented notes

        # Note pool configuration
        note_pool_mode: Pool type ("interval_set", "scale_slice", "custom")
        interval_set: Intervals from root in semitones
        root_note: Root note name (e.g., "C")
        note_count: Active notes from pool

        # Constraints
        max_consecutive_same: Max same note in a row
        max_chugs: Max consecutive muted chugs
        phrase_length_bars: Bars per phrase for tail insertion
        no_repeat_notes: Prevent immediate note repetition

        # Mutation settings
        mutation_interval_bars: Bars between mutations
        mutation_types: Allowed mutation types
    """

    preset_id: str
    name: str
    description: str = ""
    category: str = "user"

    # Timing defaults
    default_tempo_bpm: int = 140
    default_time_sig: tuple[int, int] = (4, 4)
    default_subdivision: str = "16th"

    # Rhythm configuration
    grouping_pattern: list[int] = field(default_factory=lambda: [3, 3, 2])
    accent_policy: str = "first_of_group"
    rest_probability: float = 0.12
    palm_mute_probability: float = 0.7

    # Note pool configuration
    note_pool_mode: str = "interval_set"
    interval_set: list[int] = field(default_factory=lambda: [0, 1, 6])
    root_note: str = "C"
    note_count: int = 3

    # Constraints
    max_consecutive_same: int = 3
    max_chugs: int = 2
    phrase_length_bars: int = 2
    no_repeat_notes: bool = True

    # Mutation settings
    mutation_interval_bars: int = 2
    mutation_types: list[str] = field(
        default_factory=lambda: ["shift_pattern", "swap_note", "add_slide"]
    )

    # Guitar mapping
    tuning_preset: str = "Drop C"
    string_scope: str = "single_low_string"
    fret_range: tuple[int, int] = (0, 12)

    # Drum configuration
    drum_style: str = "standard"  # standard, half_time, double_time, blast, syncopated
    drum_kick_follow: float = 0.8  # Probability kick follows guitar accents
    drum_cymbal_density: float = 0.5  # Cymbal hit density
    drum_ghost_probability: float = 0.3  # Ghost snare probability
    drum_fill_probability: float = 0.3  # Fill at phrase end probability

    # Metadata
    genre_tags: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    modified_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    def __post_init__(self):
        if not self.preset_id:
            self.preset_id = str(uuid4())[:8]

    @classmethod
    def djent_tension_332(cls) -> "Preset":
        """Djent Tension 3-3-2 preset."""
        return cls(
            preset_id="preset_djent_tension_332",
            name="Djent Tension 3-3-2",
            description="Tight rhythmic grouping with chromatic tension and tritone.",
            category="builtin",
            default_tempo_bpm=140,
            grouping_pattern=[3, 3, 2],
            accent_policy="first_of_group",
            rest_probability=0.12,
            palm_mute_probability=0.85,
            note_pool_mode="interval_set",
            interval_set=[0, 1, 6],  # Root, minor 2nd, tritone
            note_count=3,
            max_chugs=2,
            no_repeat_notes=True,
            # Syncopated drums that follow the 3-3-2 accents tightly
            drum_style="syncopated",
            drum_kick_follow=0.9,  # Kick follows guitar closely
            drum_cymbal_density=0.4,  # Less cymbal wash
            drum_ghost_probability=0.2,  # Fewer ghosts, tighter feel
            drum_fill_probability=0.25,
            genre_tags=["djent", "modern_metal", "tension"],
        )

    @classmethod
    def groove_halftime(cls) -> "Preset":
        """Groove Half-Time Stomp preset."""
        return cls(
            preset_id="preset_groove_halftime",
            name="Groove Half-Time Stomp",
            description="Heavy groove with half-time feel and minor tonality.",
            category="builtin",
            default_tempo_bpm=120,
            grouping_pattern=[4, 4, 4, 4],
            accent_policy="downbeats",
            rest_probability=0.1,
            palm_mute_probability=0.85,
            note_pool_mode="interval_set",
            interval_set=[0, 3, 5],  # Root, minor 3rd, 4th
            note_count=3,
            max_chugs=3,
            # Half-time drums: snare on 3, slower feel
            drum_style="half_time",
            drum_kick_follow=0.7,
            drum_cymbal_density=0.6,  # More ride/cymbal
            drum_ghost_probability=0.4,  # More ghost notes for groove
            drum_fill_probability=0.35,
            genre_tags=["groove", "metal", "halftime"],
        )

    @classmethod
    def odd_group_chaos(cls) -> "Preset":
        """Odd-Group Chaos preset."""
        return cls(
            preset_id="preset_odd_chaos",
            name="Odd-Group Chaos",
            description="Chaotic odd-meter groupings with chromatic cluster.",
            category="builtin",
            default_tempo_bpm=165,
            grouping_pattern=[5, 5, 6],
            accent_policy="first_of_group",
            rest_probability=0.18,
            palm_mute_probability=0.6,
            note_pool_mode="interval_set",
            interval_set=[0, 1, 2, 6],  # Chromatic cluster + tritone
            note_count=4,
            max_chugs=2,
            no_repeat_notes=True,
            # Double-time blast-influenced drums for intensity
            drum_style="double_time",
            drum_kick_follow=0.85,
            drum_cymbal_density=0.7,  # Busy cymbals
            drum_ghost_probability=0.15,  # Less ghosts, more attack
            drum_fill_probability=0.4,  # More fills for chaos
            genre_tags=["math", "chaotic", "odd_time"],
        )

    @classmethod
    def thall_polyrhythmic(cls) -> "Preset":
        """Thall Polyrhythmic preset - heavy low-tuned chugs."""
        return cls(
            preset_id="preset_thall_poly",
            name="Thall Polyrhythmic",
            description="Heavy polyrhythmic chugging with extreme low-end focus.",
            category="builtin",
            default_tempo_bpm=130,
            grouping_pattern=[7, 5, 4],
            accent_policy="first_of_group",
            rest_probability=0.15,
            palm_mute_probability=0.95,  # Almost all muted
            note_pool_mode="interval_set",
            interval_set=[0, 1],  # Just root and minor 2nd
            note_count=2,
            max_chugs=4,  # Longer chug runs
            no_repeat_notes=False,
            # Heavy syncopated drums
            drum_style="syncopated",
            drum_kick_follow=0.95,
            drum_cymbal_density=0.3,  # Sparse cymbals
            drum_ghost_probability=0.1,
            drum_fill_probability=0.2,
            genre_tags=["thall", "djent", "polyrhythm"],
        )

    @classmethod
    def blast_assault(cls) -> "Preset":
        """Blast Assault preset - extreme intensity."""
        return cls(
            preset_id="preset_blast_assault",
            name="Blast Assault",
            description="High-speed blast beat intensity with tremolo picking.",
            category="builtin",
            default_tempo_bpm=200,
            grouping_pattern=[4, 4, 4, 4],
            accent_policy="downbeats",
            rest_probability=0.05,  # Almost no rests
            palm_mute_probability=0.3,  # Less muting, more open
            note_pool_mode="interval_set",
            interval_set=[0, 1, 3, 6],  # Dissonant
            note_count=4,
            max_chugs=1,
            no_repeat_notes=False,
            # Blast beat drums
            drum_style="blast",
            drum_kick_follow=0.95,
            drum_cymbal_density=0.9,
            drum_ghost_probability=0.0,
            drum_fill_probability=0.15,
            genre_tags=["death_metal", "blast", "extreme"],
        )

    @classmethod
    def builtin_presets(cls) -> list["Preset"]:
        """Return all built-in presets."""
        return [
            cls.djent_tension_332(),
            cls.groove_halftime(),
            cls.odd_group_chaos(),
            cls.thall_polyrhythmic(),
            cls.blast_assault(),
        ]

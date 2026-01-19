"""Song parameters and generation configuration."""

from dataclasses import dataclass, field
from random import Random
from typing import Any


# Default tuning presets
TUNING_PRESETS = {
    "Drop C": ["C2", "G2", "C3", "F3", "A3", "D4"],
    "Drop A": ["A1", "E2", "A2", "D3", "F#3", "B3"],
    "Drop B": ["B1", "F#2", "B2", "E3", "G#3", "C#4"],
    "Drop D": ["D2", "A2", "D3", "G3", "B3", "E4"],
    "Standard E": ["E2", "A2", "D3", "G3", "B3", "E4"],
    "7-String Drop A": ["A1", "E2", "A2", "D3", "G3", "B3", "E4"],
    "8-String Drop E": ["E1", "B1", "E2", "A2", "D3", "G3", "B3", "E4"],
}

# Scale definitions (intervals from root)
SCALE_INTERVALS = {
    "chromatic": [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11],
    "phrygian": [0, 1, 3, 5, 7, 8, 10],
    "phrygian_dominant": [0, 1, 4, 5, 7, 8, 10],
    "minor": [0, 2, 3, 5, 7, 8, 10],
    "harmonic_minor": [0, 2, 3, 5, 7, 8, 11],
    "locrian": [0, 1, 3, 5, 6, 8, 10],
    "diminished": [0, 2, 3, 5, 6, 8, 9, 11],
    "whole_tone": [0, 2, 4, 6, 8, 10],
}

# Odd time signature pool
ODD_TIME_POOL = [(5, 4), (7, 8), (9, 8), (11, 8), (13, 8), (5, 8), (7, 4)]


@dataclass
class SongParams:
    """Parameters for song/section generation.

    All random choices during generation use the seeded RNG for determinism.

    Attributes:
        seed: Random seed for reproducibility
        bpm: Tempo in beats per minute
        tuning: Guitar tuning as list of note names
        scale_id: Scale to use for note selection
        grid_feel: "straight" (16ths) or "triplet" (triplet 8ths)
        intensity: Overall intensity 0.0-1.0
        odd_time_probability: Probability of using odd time signatures
        max_ambient_layers: Maximum ambient overlay layers
        max_fx_layers: Maximum FX overlay layers
        preset_id: Optional preset ID for generator configuration
    """

    seed: int = 0
    bpm: int = 140
    tuning: list[str] = field(default_factory=lambda: TUNING_PRESETS["Drop C"].copy())
    scale_id: str = "chromatic"
    grid_feel: str = "straight"
    intensity: float = 0.7
    odd_time_probability: float = 0.0
    time_sig: tuple[int, int] | None = None  # If set, use this instead of choosing
    max_ambient_layers: int = 1
    max_fx_layers: int = 2
    preset_id: str | None = None

    def get_rng(self) -> Random:
        """Get a seeded random number generator."""
        return Random(self.seed)

    @property
    def steps_per_beat(self) -> int:
        """Grid steps per beat based on feel."""
        return 4 if self.grid_feel == "straight" else 3

    @property
    def scale_intervals(self) -> list[int]:
        """Get intervals for the current scale."""
        return SCALE_INTERVALS.get(self.scale_id, SCALE_INTERVALS["chromatic"])

    def choose_time_signature(self, rng: Random) -> tuple[int, int]:
        """Choose a time signature based on parameters.

        Args:
            rng: Random number generator

        Returns:
            Time signature as (numerator, denominator)
        """
        # If time_sig is explicitly set, use it
        if self.time_sig is not None:
            return self.time_sig

        # Otherwise, use probability to choose odd time or 4/4
        if rng.random() < self.odd_time_probability:
            return rng.choice(ODD_TIME_POOL)
        return (4, 4)

    def choose_grid_feel(self, rng: Random) -> str:
        """Choose grid feel with some randomization.

        Args:
            rng: Random number generator

        Returns:
            "straight" or "triplet"
        """
        # Mostly use the configured feel, occasionally switch
        if rng.random() < 0.1:
            return "triplet" if self.grid_feel == "straight" else "straight"
        return self.grid_feel

    @classmethod
    def randomize(
        cls,
        seed: int,
        preset: dict[str, Any] | None = None,
    ) -> "SongParams":
        """Create randomized parameters from seed.

        Args:
            seed: Random seed
            preset: Optional preset dict to constrain randomization

        Returns:
            Randomized SongParams
        """
        rng = Random(seed)
        preset = preset or {}

        # BPM range based on intensity
        intensity = preset.get("intensity", rng.uniform(0.4, 0.9))
        bpm_min = int(100 + intensity * 40)
        bpm_max = int(140 + intensity * 60)
        bpm = preset.get("bpm", rng.randint(bpm_min, bpm_max))

        # Tuning
        tuning_name = preset.get("tuning_preset", rng.choice(["Drop C", "Drop A", "Drop B"]))
        tuning = TUNING_PRESETS.get(tuning_name, TUNING_PRESETS["Drop C"]).copy()

        # Scale
        scale_choices = ["chromatic", "phrygian", "phrygian_dominant", "minor"]
        scale_id = preset.get("scale_id", rng.choice(scale_choices))

        # Grid feel
        grid_feel = preset.get("grid_feel", "straight" if rng.random() < 0.8 else "triplet")

        # Odd time probability based on intensity
        odd_time_prob = preset.get("odd_time_probability", 0.0)
        if intensity > 0.7:
            odd_time_prob = max(odd_time_prob, rng.uniform(0, 0.3))

        return cls(
            seed=seed,
            bpm=bpm,
            tuning=tuning,
            scale_id=scale_id,
            grid_feel=grid_feel,
            intensity=intensity,
            odd_time_probability=odd_time_prob,
        )

    def clone(self, **overrides) -> "SongParams":
        """Create a copy with optional overrides."""
        data = {
            "seed": self.seed,
            "bpm": self.bpm,
            "tuning": list(self.tuning),
            "scale_id": self.scale_id,
            "grid_feel": self.grid_feel,
            "intensity": self.intensity,
            "odd_time_probability": self.odd_time_probability,
            "max_ambient_layers": self.max_ambient_layers,
            "max_fx_layers": self.max_fx_layers,
            "preset_id": self.preset_id,
        }
        data.update(overrides)
        return SongParams(**data)


@dataclass
class Slot:
    """A slot in a song structure template.

    Attributes:
        role: Section role (VERSE, CHORUS, etc.)
        min_bars: Minimum bars for this slot
        max_bars: Maximum bars for this slot
        energy_target: Target energy level 0.0-1.0
        cadence_intent: "continue", "final", or "mixed"
        allowed_generator_tags: Tags to filter generator selection
    """

    role: str
    min_bars: int = 4
    max_bars: int = 16
    energy_target: float = 0.5
    cadence_intent: str = "continue"
    allowed_generator_tags: list[str] = field(default_factory=list)

    def choose_bars(self, rng: Random) -> int:
        """Choose number of bars for this slot.

        Args:
            rng: Random number generator

        Returns:
            Number of bars (multiple of 2 or 4)
        """
        # Prefer multiples of 4
        options = [b for b in range(self.min_bars, self.max_bars + 1) if b % 4 == 0]
        if not options:
            options = [b for b in range(self.min_bars, self.max_bars + 1) if b % 2 == 0]
        if not options:
            options = list(range(self.min_bars, self.max_bars + 1))
        return rng.choice(options)

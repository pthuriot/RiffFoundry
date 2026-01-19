"""Time grid and quantization utilities."""

from dataclasses import dataclass


@dataclass
class Grid:
    """Time grid for musical events.

    Handles conversion between bar/step positions and MIDI ticks,
    as well as quantization.

    Attributes:
        time_sig_num: Time signature numerator (beats per bar)
        time_sig_den: Time signature denominator (beat unit)
        steps_per_beat: Grid resolution (4 = 16ths, 3 = triplet 8ths)
    """

    time_sig_num: int = 4
    time_sig_den: int = 4
    steps_per_beat: int = 4  # 4 = 16th notes, 3 = triplet 8ths

    @property
    def time_sig(self) -> tuple[int, int]:
        """Return time signature as tuple."""
        return (self.time_sig_num, self.time_sig_den)

    @property
    def steps_per_bar(self) -> int:
        """Total steps per bar."""
        return self.time_sig_num * self.steps_per_beat

    def bar_step_to_ticks(self, bar: int, step: int, ppq: int = 480) -> int:
        """Convert bar/step position to MIDI ticks.

        Args:
            bar: 1-based bar number
            step: 0-based step within bar
            ppq: Pulses per quarter note (ticks per beat)

        Returns:
            Absolute tick position from song start
        """
        # Calculate ticks per step
        ticks_per_step = ppq // self.steps_per_beat

        # Total steps from start
        total_steps = (bar - 1) * self.steps_per_bar + step

        return total_steps * ticks_per_step

    def ticks_to_bar_step(self, ticks: int, ppq: int = 480) -> tuple[int, int]:
        """Convert MIDI ticks to bar/step position.

        Args:
            ticks: Absolute tick position
            ppq: Pulses per quarter note

        Returns:
            Tuple of (bar, step) where bar is 1-based
        """
        ticks_per_step = ppq // self.steps_per_beat
        total_steps = ticks // ticks_per_step

        bar = total_steps // self.steps_per_bar + 1
        step = total_steps % self.steps_per_bar

        return (bar, step)

    def quantize_ticks(self, ticks: int, ppq: int = 480) -> int:
        """Quantize tick position to nearest grid step.

        Args:
            ticks: Tick position to quantize
            ppq: Pulses per quarter note

        Returns:
            Quantized tick position
        """
        ticks_per_step = ppq // self.steps_per_beat
        return round(ticks / ticks_per_step) * ticks_per_step

    def duration_steps_to_ticks(self, dur_steps: int, ppq: int = 480) -> int:
        """Convert duration in steps to ticks.

        Args:
            dur_steps: Duration in grid steps
            ppq: Pulses per quarter note

        Returns:
            Duration in ticks
        """
        ticks_per_step = ppq // self.steps_per_beat
        return dur_steps * ticks_per_step

    def ticks_to_duration_steps(self, ticks: int, ppq: int = 480) -> int:
        """Convert tick duration to steps.

        Args:
            ticks: Duration in ticks
            ppq: Pulses per quarter note

        Returns:
            Duration in grid steps
        """
        ticks_per_step = ppq // self.steps_per_beat
        return round(ticks / ticks_per_step)

    def step_to_beat(self, step: int) -> float:
        """Convert step within bar to beat position.

        Args:
            step: 0-based step within bar

        Returns:
            Beat position (0-based float)
        """
        return step / self.steps_per_beat

    def is_downbeat(self, step: int) -> bool:
        """Check if step is on a downbeat (start of beat).

        Args:
            step: 0-based step within bar

        Returns:
            True if step is on a beat boundary
        """
        return step % self.steps_per_beat == 0

    def is_bar_start(self, step: int) -> bool:
        """Check if step is the start of a bar.

        Args:
            step: 0-based step within bar

        Returns:
            True if step is 0
        """
        return step == 0

    def beat_number(self, step: int) -> int:
        """Get the beat number (1-based) for a step.

        Args:
            step: 0-based step within bar

        Returns:
            Beat number (1 to time_sig_num)
        """
        return step // self.steps_per_beat + 1

    @classmethod
    def from_time_sig(
        cls, time_sig: tuple[int, int], grid_feel: str = "straight"
    ) -> "Grid":
        """Create grid from time signature and feel.

        Args:
            time_sig: Time signature as (numerator, denominator)
            grid_feel: "straight" for 16ths, "triplet" for triplet 8ths

        Returns:
            Grid configured for the time signature
        """
        steps_per_beat = 4 if grid_feel == "straight" else 3
        return cls(
            time_sig_num=time_sig[0],
            time_sig_den=time_sig[1],
            steps_per_beat=steps_per_beat,
        )

    @classmethod
    def straight_4_4(cls) -> "Grid":
        """Standard 4/4 with 16th note grid."""
        return cls(time_sig_num=4, time_sig_den=4, steps_per_beat=4)

    @classmethod
    def triplet_4_4(cls) -> "Grid":
        """4/4 with triplet 8th note grid."""
        return cls(time_sig_num=4, time_sig_den=4, steps_per_beat=3)

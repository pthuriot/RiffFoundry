"""Riff token language for abstract riff representation.

Tokens represent rhythmic/pitch events before mapping to actual MIDI notes.
This allows for rhythm-first generation and easy mutation.

Token Language:
    R = Rest (silence)
    P = Pedal/open chug (lowest string, usually open or pedal tone)
    F = Fretted hit (pitched note from note pool)
    X = Stop/choke (muted choke, abrupt cutoff)
    H = High accent (emphasized hit, often higher pitch)
    S = Sustain (continue previous note)
    D = Dead note (percussive muted hit, no pitch)
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Iterator


class Token(str, Enum):
    """Riff token types."""

    REST = "R"
    PEDAL = "P"
    FRETTED = "F"
    STOP = "X"
    HIGH = "H"
    SUSTAIN = "S"
    DEAD = "D"

    @property
    def is_onset(self) -> bool:
        """Check if token represents a note onset."""
        return self in (Token.PEDAL, Token.FRETTED, Token.HIGH)

    @property
    def is_silence(self) -> bool:
        """Check if token represents silence."""
        return self in (Token.REST, Token.STOP)

    @property
    def is_muted(self) -> bool:
        """Check if token should be palm muted."""
        return self == Token.DEAD

    @property
    def is_pitched(self) -> bool:
        """Check if token requires pitch assignment."""
        return self in (Token.PEDAL, Token.FRETTED, Token.HIGH)

    @classmethod
    def from_char(cls, char: str) -> "Token":
        """Parse a single character to Token."""
        char = char.upper()
        for token in cls:
            if token.value == char:
                return token
        raise ValueError(f"Unknown token character: {char}")


@dataclass
class TokenEvent:
    """A token with position and optional metadata.

    Attributes:
        token: The token type
        bar: 1-based bar number
        step: 0-based step within bar
        duration: Duration in steps
        accent: Whether this event is accented
        velocity_hint: Velocity modifier (-1 to 1)
        pitch_hint: Pitch selection hint (e.g., "root", "high", index)
    """

    token: Token
    bar: int
    step: int
    duration: int = 1
    accent: bool = False
    velocity_hint: float = 0.0
    pitch_hint: str | int | None = None

    @property
    def is_onset(self) -> bool:
        return self.token.is_onset

    @property
    def is_silence(self) -> bool:
        return self.token.is_silence


@dataclass
class TokenStream:
    """A sequence of token events representing a riff pattern.

    Attributes:
        events: List of token events
        bars: Number of bars
        steps_per_bar: Grid resolution
        trace: Debug/provenance info
    """

    events: list[TokenEvent] = field(default_factory=list)
    bars: int = 4
    steps_per_bar: int = 16
    trace: dict = field(default_factory=dict)

    def __len__(self) -> int:
        return len(self.events)

    def __iter__(self) -> Iterator[TokenEvent]:
        return iter(self.events)

    def __getitem__(self, idx: int) -> TokenEvent:
        return self.events[idx]

    def add(self, event: TokenEvent) -> None:
        """Add a token event to the stream."""
        self.events.append(event)

    def add_token(
        self,
        token: Token,
        bar: int,
        step: int,
        duration: int = 1,
        accent: bool = False,
    ) -> None:
        """Add a token by components."""
        self.events.append(
            TokenEvent(
                token=token,
                bar=bar,
                step=step,
                duration=duration,
                accent=accent,
            )
        )

    @property
    def total_steps(self) -> int:
        """Total steps in the stream."""
        return self.bars * self.steps_per_bar

    @property
    def onset_count(self) -> int:
        """Count of note onset events."""
        return sum(1 for e in self.events if e.is_onset)

    @property
    def rest_count(self) -> int:
        """Count of rest/silence events."""
        return sum(1 for e in self.events if e.is_silence)

    @property
    def density(self) -> float:
        """Ratio of onsets to total possible positions."""
        if self.total_steps == 0:
            return 0.0
        return self.onset_count / self.total_steps

    def onsets_only(self) -> list[TokenEvent]:
        """Get only onset events."""
        return [e for e in self.events if e.is_onset]

    def get_events_in_bar(self, bar: int) -> list[TokenEvent]:
        """Get all events in a specific bar."""
        return [e for e in self.events if e.bar == bar]

    def get_accent_positions(self) -> list[tuple[int, int]]:
        """Get (bar, step) positions of accented events."""
        return [(e.bar, e.step) for e in self.events if e.accent]

    def to_string(self) -> str:
        """Convert to compact string representation.

        Returns a string like "P-PF--X-P-PF--P-" for one bar.
        """
        # Build grid
        grid = [["-" for _ in range(self.steps_per_bar)] for _ in range(self.bars)]

        for event in self.events:
            if 1 <= event.bar <= self.bars and 0 <= event.step < self.steps_per_bar:
                grid[event.bar - 1][event.step] = event.token.value

        return "|".join("".join(bar) for bar in grid)

    @classmethod
    def from_string(cls, s: str, steps_per_bar: int = 16) -> "TokenStream":
        """Parse from compact string representation.

        Args:
            s: String like "P-PF--X-|P-PF--P-" (bars separated by |)
            steps_per_bar: Grid resolution

        Returns:
            Parsed TokenStream
        """
        bars_str = s.split("|")
        stream = cls(bars=len(bars_str), steps_per_bar=steps_per_bar)

        for bar_idx, bar_str in enumerate(bars_str):
            for step, char in enumerate(bar_str):
                if char != "-" and step < steps_per_bar:
                    try:
                        token = Token.from_char(char)
                        stream.add_token(token, bar=bar_idx + 1, step=step)
                    except ValueError:
                        pass  # Skip unknown characters

        return stream

    @classmethod
    def from_bits(
        cls,
        bits: list[int],
        bars: int,
        steps_per_bar: int,
        one_token: Token = Token.PEDAL,
        zero_token: Token = Token.REST,
        dead_probability: float = 0.0,
        rng=None,
    ) -> "TokenStream":
        """Create from binary bit pattern.

        Args:
            bits: List of 0s and 1s
            bars: Number of bars
            steps_per_bar: Grid resolution
            one_token: Token for 1 bits
            zero_token: Token for 0 bits
            dead_probability: Chance to replace 0 with dead note
            rng: Random generator for dead note probability

        Returns:
            TokenStream from bit pattern
        """
        stream = cls(bars=bars, steps_per_bar=steps_per_bar)
        total_steps = bars * steps_per_bar

        for i, bit in enumerate(bits[:total_steps]):
            bar = i // steps_per_bar + 1
            step = i % steps_per_bar

            if bit == 1:
                stream.add_token(one_token, bar, step)
            else:
                # Optionally add dead notes instead of rests
                if rng and rng.random() < dead_probability:
                    stream.add_token(Token.DEAD, bar, step)
                elif zero_token != Token.REST:
                    stream.add_token(zero_token, bar, step)
                # Skip pure rests (implicit)

        return stream

    def clone(self) -> "TokenStream":
        """Create a deep copy of the stream."""
        new_stream = TokenStream(
            bars=self.bars,
            steps_per_bar=self.steps_per_bar,
            trace=dict(self.trace),
        )
        new_stream.events = [
            TokenEvent(
                token=e.token,
                bar=e.bar,
                step=e.step,
                duration=e.duration,
                accent=e.accent,
                velocity_hint=e.velocity_hint,
                pitch_hint=e.pitch_hint,
            )
            for e in self.events
        ]
        return new_stream

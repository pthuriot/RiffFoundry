"""Base protocol and classes for section generators."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from random import Random
from typing import Any, Protocol, runtime_checkable

from rifffoundry.core.models import Section, SectionRole
from rifffoundry.core.params import SongParams, Slot


@dataclass
class GeneratorResult:
    """Result from a generator.

    Attributes:
        section: The generated section
        trace: Debug/provenance information
        score: Quality score (0.0 to 1.0)
        novelty_score: Novelty vs references (0.0 to 1.0)
    """

    section: Section
    trace: dict[str, Any] = field(default_factory=dict)
    score: float = 1.0
    novelty_score: float = 1.0


@runtime_checkable
class SectionGeneratorProtocol(Protocol):
    """Protocol that all section generators must implement."""

    def name(self) -> str:
        """Return generator name."""
        ...

    def tags(self) -> set[str]:
        """Return generator tags for filtering."""
        ...

    def suitable(self, params: SongParams, slot: Slot) -> bool:
        """Check if generator is suitable for this context."""
        ...

    def weight(self, params: SongParams, slot: Slot) -> float:
        """Return selection weight (higher = more likely to be chosen)."""
        ...

    def generate(
        self,
        params: SongParams,
        slot: Slot,
        style_pack: Any | None,
        rng: Random,
    ) -> GeneratorResult:
        """Generate a section."""
        ...


class SectionGenerator(ABC):
    """Base class for section generators.

    Provides common functionality and enforces the protocol.
    """

    @abstractmethod
    def name(self) -> str:
        """Return generator name."""
        pass

    def tags(self) -> set[str]:
        """Return generator tags. Override in subclasses."""
        return set()

    def suitable(self, params: SongParams, slot: Slot) -> bool:
        """Check if generator is suitable. Override for restrictions."""
        return True

    def weight(self, params: SongParams, slot: Slot) -> float:
        """Return selection weight. Override for preference tuning."""
        return 1.0

    @abstractmethod
    def generate(
        self,
        params: SongParams,
        slot: Slot,
        style_pack: Any | None,
        rng: Random,
    ) -> GeneratorResult:
        """Generate a section. Must be implemented."""
        pass

    def _create_section(
        self,
        slot: Slot,
        params: SongParams,
        bars: int,
        rng: Random,
    ) -> Section:
        """Helper to create a base section.

        Args:
            slot: Slot configuration
            params: Song parameters
            bars: Number of bars
            rng: Random generator

        Returns:
            Empty section with metadata
        """
        time_sig = params.choose_time_signature(rng)
        steps_per_beat = params.steps_per_beat

        return Section(
            section_id="",  # Auto-generated
            role=SectionRole(slot.role),
            bars=bars,
            time_sig=time_sig,
            steps_per_beat=steps_per_beat,
            trace={"generator": self.name()},
        )

    def _apply_accents(
        self,
        section: Section,
        grouping_pattern: list[int],
        accent_policy: str = "first_of_group",
    ) -> None:
        """Apply accent tags based on grouping pattern.

        Args:
            section: Section to modify
            grouping_pattern: Rhythmic grouping (e.g., [3, 3, 2])
            accent_policy: Accent rule ("first_of_group", "downbeats", etc.)
        """
        if accent_policy == "first_of_group":
            # Build accent positions based on grouping
            accent_steps = set()
            group_cycle = sum(grouping_pattern)

            for bar in range(1, section.bars + 1):
                step = 0
                while step < section.steps_per_bar:
                    cycle_pos = step % group_cycle
                    cumulative = 0
                    for group_size in grouping_pattern:
                        if cycle_pos == cumulative:
                            accent_steps.add((bar, step))
                            break
                        cumulative += group_size
                    step += 1

            for event in section.events:
                if (event.bar, event.step) in accent_steps:
                    event.tags.add("accent")

        elif accent_policy == "downbeats":
            for event in section.events:
                if event.step % section.steps_per_beat == 0:
                    event.tags.add("accent")

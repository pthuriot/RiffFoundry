"""Generator registry and selection."""

from random import Random
from typing import Any

from rifffoundry.core.params import SongParams, Slot
from rifffoundry.generators.base import SectionGenerator, GeneratorResult


class GeneratorRegistry:
    """Registry for section generators with weighted selection."""

    def __init__(self):
        """Initialize empty registry."""
        self._generators: dict[str, SectionGenerator] = {}
        self._usage_counts: dict[str, int] = {}

    def register(self, generator: SectionGenerator) -> None:
        """Register a generator.

        Args:
            generator: Generator to register
        """
        self._generators[generator.name()] = generator
        self._usage_counts[generator.name()] = 0

    def unregister(self, name: str) -> None:
        """Unregister a generator by name.

        Args:
            name: Generator name
        """
        if name in self._generators:
            del self._generators[name]
            del self._usage_counts[name]

    def get(self, name: str) -> SectionGenerator | None:
        """Get a generator by name.

        Args:
            name: Generator name

        Returns:
            Generator or None if not found
        """
        return self._generators.get(name)

    def list_all(self) -> list[str]:
        """List all registered generator names."""
        return list(self._generators.keys())

    def find_suitable(
        self,
        params: SongParams,
        slot: Slot,
    ) -> list[SectionGenerator]:
        """Find all generators suitable for context.

        Args:
            params: Song parameters
            slot: Slot configuration

        Returns:
            List of suitable generators
        """
        suitable = []
        for gen in self._generators.values():
            if gen.suitable(params, slot):
                # Check tag filtering if slot has restrictions
                if slot.allowed_generator_tags:
                    if gen.tags() & set(slot.allowed_generator_tags):
                        suitable.append(gen)
                else:
                    suitable.append(gen)
        return suitable

    def select(
        self,
        params: SongParams,
        slot: Slot,
        rng: Random,
        diversity_bias: float = 0.3,
    ) -> SectionGenerator | None:
        """Select a generator using weighted random choice.

        Args:
            params: Song parameters
            slot: Slot configuration
            rng: Random generator
            diversity_bias: Penalty for recently used generators (0.0-1.0)

        Returns:
            Selected generator or None if no suitable generators
        """
        candidates = self.find_suitable(params, slot)
        if not candidates:
            return None

        if len(candidates) == 1:
            return candidates[0]

        # Calculate weights with diversity penalty
        weights = []
        for gen in candidates:
            base_weight = max(0.0, gen.weight(params, slot))

            # Apply diversity penalty based on usage
            usage = self._usage_counts.get(gen.name(), 0)
            penalty = (1.0 - diversity_bias) ** usage
            weight = base_weight * penalty

            weights.append(weight)

        # Normalize weights
        total = sum(weights)
        if total == 0:
            return rng.choice(candidates)

        # Weighted random selection
        r = rng.random() * total
        cumulative = 0.0
        for gen, weight in zip(candidates, weights):
            cumulative += weight
            if r <= cumulative:
                # Track usage
                self._usage_counts[gen.name()] = self._usage_counts.get(gen.name(), 0) + 1
                return gen

        return candidates[-1]

    def generate(
        self,
        params: SongParams,
        slot: Slot,
        style_pack: Any | None,
        rng: Random,
        generator_name: str | None = None,
    ) -> GeneratorResult | None:
        """Select and run a generator.

        Args:
            params: Song parameters
            slot: Slot configuration
            style_pack: Optional style pack for style matching
            rng: Random generator
            generator_name: Optional specific generator to use

        Returns:
            Generated section result or None
        """
        if generator_name:
            generator = self.get(generator_name)
            if not generator:
                return None
        else:
            generator = self.select(params, slot, rng)
            if not generator:
                return None

        result = generator.generate(params, slot, style_pack, rng)
        result.trace["selected_generator"] = generator.name()

        return result

    def reset_usage(self) -> None:
        """Reset usage counts for diversity tracking."""
        self._usage_counts = {name: 0 for name in self._generators}


# Global default registry
_default_registry: GeneratorRegistry | None = None


def get_default_registry() -> GeneratorRegistry:
    """Get the default generator registry.

    Lazily initializes and registers all built-in generators.

    Returns:
        Default GeneratorRegistry
    """
    global _default_registry
    if _default_registry is None:
        _default_registry = GeneratorRegistry()
        _register_builtin_generators(_default_registry)
    return _default_registry


def _register_builtin_generators(registry: GeneratorRegistry) -> None:
    """Register all built-in generators.

    Args:
        registry: Registry to populate
    """
    # Import generators here to avoid circular imports
    from rifffoundry.generators.sidewalk_pattern import SidewalkPatternGenerator
    from rifffoundry.generators.openchord_pulse import OpenChordPulseGenerator
    from rifffoundry.generators.djent_token_core import DjentTokenCoreGenerator
    from rifffoundry.generators.tails import TailAuthorGenerator
    from rifffoundry.generators.transitions import TransitionConnectorGenerator
    from rifffoundry.generators.riffpart_recombiner import RiffPartRecombinerGenerator

    registry.register(SidewalkPatternGenerator())
    registry.register(OpenChordPulseGenerator())
    registry.register(DjentTokenCoreGenerator())
    registry.register(TailAuthorGenerator())
    registry.register(TransitionConnectorGenerator())
    registry.register(RiffPartRecombinerGenerator())

"""Deterministic seed management for reproducible generation."""

import os
import time
from random import Random


def create_rng(seed: int) -> Random:
    """Create a seeded random number generator.

    Args:
        seed: Integer seed for reproducibility

    Returns:
        Seeded Random instance
    """
    return Random(seed)


def random_seed() -> int:
    """Generate a random seed using system entropy.

    Returns:
        Random integer seed
    """
    # Combine multiple entropy sources
    entropy = os.urandom(8)
    time_component = int(time.time() * 1000000)

    # Convert bytes to int and combine
    entropy_int = int.from_bytes(entropy, "big")
    return (entropy_int ^ time_component) & 0x7FFFFFFF  # Keep positive


def seed_from_string(s: str) -> int:
    """Generate a deterministic seed from a string.

    Args:
        s: Input string

    Returns:
        Deterministic seed based on string content
    """
    return hash(s) & 0x7FFFFFFF


def derive_seed(parent_seed: int, index: int) -> int:
    """Derive a child seed from a parent seed and index.

    Useful for generating multiple related items with different seeds
    that are all deterministically derived from one master seed.

    Args:
        parent_seed: Parent/master seed
        index: Index for this child

    Returns:
        Derived seed
    """
    rng = Random(parent_seed)
    for _ in range(index + 1):
        derived = rng.randint(0, 0x7FFFFFFF)
    return derived


class SeedManager:
    """Manages seed allocation for multi-stage generation.

    Ensures each stage of generation gets a unique but deterministic
    seed derived from a master seed.
    """

    def __init__(self, master_seed: int):
        """Initialize with master seed.

        Args:
            master_seed: The master seed for all derived seeds
        """
        self.master_seed = master_seed
        self._rng = Random(master_seed)
        self._allocated: dict[str, int] = {}

    def get_seed(self, stage: str) -> int:
        """Get seed for a named stage.

        Calling with the same stage name returns the same seed.

        Args:
            stage: Stage identifier (e.g., "rhythm", "notes", "drums")

        Returns:
            Seed for this stage
        """
        if stage not in self._allocated:
            self._allocated[stage] = self._rng.randint(0, 0x7FFFFFFF)
        return self._allocated[stage]

    def get_indexed_seed(self, stage: str, index: int) -> int:
        """Get seed for an indexed item within a stage.

        Args:
            stage: Stage identifier
            index: Item index

        Returns:
            Seed for this specific item
        """
        stage_seed = self.get_seed(stage)
        return derive_seed(stage_seed, index)

    def reset(self) -> None:
        """Reset to initial state with same master seed."""
        self._rng = Random(self.master_seed)
        self._allocated.clear()

"""Song structure templates."""

from dataclasses import dataclass, field
from random import Random

from rifffoundry.core.params import Slot


@dataclass
class StructureTemplate:
    """Template for song structure.

    Attributes:
        template_id: Unique identifier
        name: Display name
        slots: List of section slots
        description: Optional description
    """

    template_id: str
    name: str
    slots: list[Slot]
    description: str = ""

    @property
    def total_slots(self) -> int:
        """Number of slots in template."""
        return len(self.slots)

    def get_slot(self, index: int) -> Slot | None:
        """Get slot by index."""
        if 0 <= index < len(self.slots):
            return self.slots[index]
        return None


# Default structure templates
DEFAULT_TEMPLATES: dict[str, StructureTemplate] = {}


def _init_templates() -> None:
    """Initialize default templates."""
    global DEFAULT_TEMPLATES

    # TPL_01: Standard song structure
    DEFAULT_TEMPLATES["TPL_01"] = StructureTemplate(
        template_id="TPL_01",
        name="Standard Metal Structure",
        description="Classic intro-verse-chorus-breakdown format",
        slots=[
            Slot(role="INTRO", min_bars=4, max_bars=8, energy_target=0.4),
            Slot(role="VERSE", min_bars=8, max_bars=16, energy_target=0.6),
            Slot(role="CHORUS", min_bars=8, max_bars=8, energy_target=0.8),
            Slot(role="VERSE", min_bars=8, max_bars=16, energy_target=0.6),
            Slot(role="CHORUS", min_bars=8, max_bars=8, energy_target=0.8),
            Slot(role="BREAKDOWN", min_bars=8, max_bars=16, energy_target=0.9),
            Slot(role="CHORUS", min_bars=8, max_bars=8, energy_target=0.85),
            Slot(role="OUTRO", min_bars=4, max_bars=8, energy_target=0.3, cadence_intent="final"),
        ],
    )

    # TPL_02: Extended structure with pre-chorus and bridge
    DEFAULT_TEMPLATES["TPL_02"] = StructureTemplate(
        template_id="TPL_02",
        name="Extended Song Structure",
        description="Full arrangement with pre-chorus and bridge",
        slots=[
            Slot(role="INTRO", min_bars=4, max_bars=8, energy_target=0.3),
            Slot(role="VERSE", min_bars=8, max_bars=16, energy_target=0.5),
            Slot(role="PRECHORUS", min_bars=4, max_bars=8, energy_target=0.65),
            Slot(role="CHORUS", min_bars=8, max_bars=8, energy_target=0.8),
            Slot(role="VERSE", min_bars=8, max_bars=16, energy_target=0.55),
            Slot(role="CHORUS", min_bars=8, max_bars=8, energy_target=0.8),
            Slot(role="BRIDGE", min_bars=8, max_bars=12, energy_target=0.4),
            Slot(role="CHORUS", min_bars=8, max_bars=8, energy_target=0.9),
            Slot(role="OUTRO", min_bars=4, max_bars=8, energy_target=0.3, cadence_intent="final"),
        ],
    )

    # TPL_03: Mini/riff-focused
    DEFAULT_TEMPLATES["TPL_03_MINI"] = StructureTemplate(
        template_id="TPL_03_MINI",
        name="Riff Showcase",
        description="Short format for riff ideas",
        slots=[
            Slot(role="RIFF", min_bars=4, max_bars=8, energy_target=0.7),
            Slot(role="RIFF", min_bars=4, max_bars=8, energy_target=0.75),  # Variation
            Slot(role="RIFF", min_bars=4, max_bars=8, energy_target=0.7),  # Reprise
            Slot(role="RIFF", min_bars=2, max_bars=4, energy_target=0.8, cadence_intent="final"),
        ],
    )

    # TPL_04: Progressive
    DEFAULT_TEMPLATES["TPL_04_PROG"] = StructureTemplate(
        template_id="TPL_04_PROG",
        name="Progressive Structure",
        description="Extended progressive arrangement",
        slots=[
            Slot(role="INTRO", min_bars=8, max_bars=16, energy_target=0.3),
            Slot(role="VERSE", min_bars=8, max_bars=16, energy_target=0.5),
            Slot(role="TRANSITION", min_bars=4, max_bars=8, energy_target=0.6),
            Slot(role="VERSE", min_bars=8, max_bars=16, energy_target=0.55),
            Slot(role="CHORUS", min_bars=8, max_bars=12, energy_target=0.75),
            Slot(role="BRIDGE", min_bars=8, max_bars=16, energy_target=0.4),
            Slot(role="BREAKDOWN", min_bars=8, max_bars=16, energy_target=0.85),
            Slot(role="CHORUS", min_bars=8, max_bars=12, energy_target=0.8),
            Slot(role="OUTRO", min_bars=8, max_bars=16, energy_target=0.25, cadence_intent="final"),
        ],
    )

    # TPL_05: Breakdown-heavy
    DEFAULT_TEMPLATES["TPL_05_HEAVY"] = StructureTemplate(
        template_id="TPL_05_HEAVY",
        name="Breakdown Heavy",
        description="Multiple breakdowns for maximum heaviness",
        slots=[
            Slot(role="INTRO", min_bars=4, max_bars=8, energy_target=0.5),
            Slot(role="VERSE", min_bars=8, max_bars=8, energy_target=0.6),
            Slot(role="BREAKDOWN", min_bars=8, max_bars=8, energy_target=0.85),
            Slot(role="VERSE", min_bars=8, max_bars=8, energy_target=0.65),
            Slot(role="CHORUS", min_bars=8, max_bars=8, energy_target=0.75),
            Slot(role="BREAKDOWN", min_bars=8, max_bars=16, energy_target=0.95),
            Slot(role="CHORUS", min_bars=8, max_bars=8, energy_target=0.8),
            Slot(role="BREAKDOWN", min_bars=4, max_bars=8, energy_target=1.0, cadence_intent="final"),
        ],
    )


# Initialize on module load
_init_templates()


def load_default_templates() -> dict[str, StructureTemplate]:
    """Get all default structure templates.

    Returns:
        Dict of template_id -> StructureTemplate
    """
    return DEFAULT_TEMPLATES.copy()


def get_template(template_id: str) -> StructureTemplate | None:
    """Get a template by ID.

    Args:
        template_id: Template identifier

    Returns:
        Template or None if not found
    """
    return DEFAULT_TEMPLATES.get(template_id)


def pick_template(rng: Random, templates: dict[str, StructureTemplate] | None = None) -> StructureTemplate:
    """Randomly select a template.

    Args:
        rng: Random generator
        templates: Optional templates dict (uses defaults if None)

    Returns:
        Randomly selected template
    """
    templates = templates or DEFAULT_TEMPLATES
    template_list = list(templates.values())
    return rng.choice(template_list)

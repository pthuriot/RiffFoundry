"""Style system for learning from references (no ML required)."""

from rifffoundry.style.features import (
    StyleFeatures,
    RhythmFeatures,
    PitchFeatures,
    ArticulationFeatures,
    FeatureExtractor,
)
from rifffoundry.style.stylepack import StylePack, list_style_packs
from rifffoundry.style.ratings import (
    Rating,
    UserPreferences,
    RatingManager,
    get_rating_manager,
)

__all__ = [
    "StyleFeatures",
    "RhythmFeatures",
    "PitchFeatures",
    "ArticulationFeatures",
    "FeatureExtractor",
    "StylePack",
    "list_style_packs",
    "Rating",
    "UserPreferences",
    "RatingManager",
    "get_rating_manager",
]

"""User rating feedback system.

Collects user ratings for generated content and uses them to:
- Build preference profiles
- Weight generator selection
- Influence future generation parameters
"""

import json
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Any

from rifffoundry.core.models import Section
from rifffoundry.style.features import StyleFeatures, FeatureExtractor
from rifffoundry.utils.paths import get_data_dir
from rifffoundry.utils.debug_logger import info, debug


@dataclass
class Rating:
    """A single rating record."""
    rating_id: str
    seed: int
    rating: int  # 1-5 stars
    generator: str
    timestamp: str
    features: dict[str, Any] = field(default_factory=dict)
    tags: list[str] = field(default_factory=list)
    notes: str = ""


@dataclass
class UserPreferences:
    """Aggregated user preferences from ratings."""

    # Preferred generators (name -> average rating)
    generator_ratings: dict[str, float] = field(default_factory=dict)
    generator_counts: dict[str, int] = field(default_factory=dict)

    # Feature preferences (feature -> preferred value range)
    preferred_density: tuple[float, float] = (0.4, 0.7)
    preferred_rest_ratio: tuple[float, float] = (0.2, 0.4)
    preferred_groupings: list[list[int]] = field(default_factory=list)

    # Tag preferences
    preferred_tags: dict[str, float] = field(default_factory=dict)
    avoided_tags: list[str] = field(default_factory=list)


class RatingManager:
    """Manages user ratings and preference learning."""

    def __init__(self, data_dir: Path | None = None):
        """Initialize rating manager.

        Args:
            data_dir: Directory for rating storage
        """
        self._data_dir = data_dir or get_data_dir() / "Ratings"
        self._ratings_file = self._data_dir / "ratings.json"
        self._prefs_file = self._data_dir / "preferences.json"

        self._ratings: list[Rating] = []
        self._preferences = UserPreferences()
        self._extractor = FeatureExtractor()

        self._load_ratings()

    def _load_ratings(self) -> None:
        """Load ratings from disk."""
        if self._ratings_file.exists():
            try:
                with open(self._ratings_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self._ratings = [
                        Rating(**r) for r in data.get("ratings", [])
                    ]
                info(f"Loaded {len(self._ratings)} ratings")
            except Exception as e:
                debug(f"Failed to load ratings: {e}")

        if self._prefs_file.exists():
            try:
                with open(self._prefs_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self._preferences = UserPreferences(
                        generator_ratings=data.get("generator_ratings", {}),
                        generator_counts=data.get("generator_counts", {}),
                        preferred_density=tuple(data.get("preferred_density", [0.4, 0.7])),
                        preferred_rest_ratio=tuple(data.get("preferred_rest_ratio", [0.2, 0.4])),
                        preferred_groupings=data.get("preferred_groupings", []),
                        preferred_tags=data.get("preferred_tags", {}),
                        avoided_tags=data.get("avoided_tags", []),
                    )
            except Exception as e:
                debug(f"Failed to load preferences: {e}")

    def _save_ratings(self) -> None:
        """Save ratings to disk."""
        self._data_dir.mkdir(parents=True, exist_ok=True)

        # Save ratings
        with open(self._ratings_file, "w", encoding="utf-8") as f:
            json.dump({
                "ratings": [asdict(r) for r in self._ratings],
            }, f, indent=2)

        # Save preferences
        with open(self._prefs_file, "w", encoding="utf-8") as f:
            json.dump({
                "generator_ratings": self._preferences.generator_ratings,
                "generator_counts": self._preferences.generator_counts,
                "preferred_density": list(self._preferences.preferred_density),
                "preferred_rest_ratio": list(self._preferences.preferred_rest_ratio),
                "preferred_groupings": self._preferences.preferred_groupings,
                "preferred_tags": self._preferences.preferred_tags,
                "avoided_tags": self._preferences.avoided_tags,
            }, f, indent=2)

    def rate(
        self,
        section: Section,
        rating: int,
        seed: int,
        generator: str,
        tags: list[str] | None = None,
        notes: str = "",
    ) -> Rating:
        """Record a user rating.

        Args:
            section: The rated section
            rating: Rating value (1-5)
            seed: Generation seed
            generator: Generator name
            tags: Optional user tags
            notes: Optional user notes

        Returns:
            Created Rating record
        """
        rating = max(1, min(5, rating))

        # Extract features for learning
        features = self._extractor.extract_from_section(section)
        feature_dict = {
            "notes_per_bar": features.rhythm.notes_per_bar,
            "rest_ratio": features.rhythm.rest_ratio,
            "grouping": features.rhythm.detected_grouping,
            "staccato_ratio": features.articulation.staccato_ratio,
            "palm_mute_ratio": features.articulation.palm_mute_ratio,
        }

        record = Rating(
            rating_id=f"rating_{seed}_{len(self._ratings)}",
            seed=seed,
            rating=rating,
            generator=generator,
            timestamp=datetime.now().isoformat(),
            features=feature_dict,
            tags=tags or [],
            notes=notes,
        )

        self._ratings.append(record)
        self._update_preferences(record, features)
        self._save_ratings()

        info(f"Recorded rating: {rating}/5 for seed {seed} (gen: {generator})")
        return record

    def _update_preferences(self, record: Rating, features: StyleFeatures) -> None:
        """Update preferences based on new rating."""
        gen = record.generator
        rating = record.rating

        # Update generator ratings (running average)
        current_avg = self._preferences.generator_ratings.get(gen, 0.0)
        current_count = self._preferences.generator_counts.get(gen, 0)

        new_count = current_count + 1
        new_avg = (current_avg * current_count + rating) / new_count

        self._preferences.generator_ratings[gen] = new_avg
        self._preferences.generator_counts[gen] = new_count

        # Learn from high ratings (4-5)
        if rating >= 4:
            # Update density preferences
            density = features.rhythm.notes_per_bar / 16  # Normalize
            self._expand_range("preferred_density", density)

            # Update rest ratio preferences
            self._expand_range("preferred_rest_ratio", features.rhythm.rest_ratio)

            # Track preferred groupings
            grouping = features.rhythm.detected_grouping
            if grouping and grouping not in self._preferences.preferred_groupings:
                self._preferences.preferred_groupings.append(grouping)
                # Keep only top 5
                if len(self._preferences.preferred_groupings) > 5:
                    self._preferences.preferred_groupings.pop(0)

            # Track preferred tags
            for tag in record.tags:
                current = self._preferences.preferred_tags.get(tag, 0.0)
                self._preferences.preferred_tags[tag] = current + 0.2

        # Learn from low ratings (1-2)
        if rating <= 2:
            for tag in record.tags:
                if tag not in self._preferences.avoided_tags:
                    self._preferences.avoided_tags.append(tag)

    def _expand_range(self, attr: str, value: float) -> None:
        """Expand a preference range to include value."""
        current = getattr(self._preferences, attr)
        low, high = current

        # Weighted expansion (move slowly toward rated values)
        new_low = low * 0.9 + min(low, value) * 0.1
        new_high = high * 0.9 + max(high, value) * 0.1

        setattr(self._preferences, attr, (new_low, new_high))

    def get_generator_weight(self, generator: str) -> float:
        """Get preference weight for a generator.

        Args:
            generator: Generator name

        Returns:
            Weight multiplier (1.0 = neutral)
        """
        if generator not in self._preferences.generator_ratings:
            return 1.0

        avg_rating = self._preferences.generator_ratings[generator]
        count = self._preferences.generator_counts.get(generator, 1)

        # Weight based on rating and confidence
        # Rating 3 = neutral (1.0), 5 = 1.5, 1 = 0.5
        base_weight = 0.5 + (avg_rating - 1) * 0.25

        # Increase confidence with more ratings (up to 10)
        confidence = min(1.0, count / 10)

        # Blend toward neutral with low confidence
        weight = base_weight * confidence + 1.0 * (1 - confidence)

        return weight

    def get_preferences(self) -> UserPreferences:
        """Get current user preferences.

        Returns:
            UserPreferences object
        """
        return self._preferences

    def get_recent_ratings(self, count: int = 10) -> list[Rating]:
        """Get most recent ratings.

        Args:
            count: Number of ratings to return

        Returns:
            List of recent ratings
        """
        return self._ratings[-count:]

    def get_ratings_for_generator(self, generator: str) -> list[Rating]:
        """Get all ratings for a specific generator.

        Args:
            generator: Generator name

        Returns:
            List of ratings
        """
        return [r for r in self._ratings if r.generator == generator]

    def get_average_rating(self, generator: str | None = None) -> float:
        """Get average rating.

        Args:
            generator: Optional generator filter

        Returns:
            Average rating (0.0 if no ratings)
        """
        if generator:
            ratings = self.get_ratings_for_generator(generator)
        else:
            ratings = self._ratings

        if not ratings:
            return 0.0

        return sum(r.rating for r in ratings) / len(ratings)


# Global rating manager
_rating_manager: RatingManager | None = None


def get_rating_manager() -> RatingManager:
    """Get the global rating manager.

    Returns:
        RatingManager instance
    """
    global _rating_manager
    if _rating_manager is None:
        _rating_manager = RatingManager()
    return _rating_manager

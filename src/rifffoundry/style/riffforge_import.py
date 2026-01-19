"""Import RiffForge fingerprint exports into RiffFoundry StylePacks.

Converts aggregated fingerprint data from RiffForge into a StylePack
that generators can use for style-biased generation.

Usage:
    from rifffoundry.style.riffforge_import import import_riffforge_export
    pack = import_riffforge_export("path/to/style_export.json")
    pack.save("my_stylepack")
"""

import json
from pathlib import Path
from typing import Any

from rifffoundry.style.stylepack import StylePack
from rifffoundry.style.features import (
    RhythmFeatures,
    PitchFeatures,
    ArticulationFeatures,
)
from rifffoundry.utils.debug_logger import info, debug


def import_riffforge_export(
    path: str | Path,
    name: str | None = None,
) -> StylePack:
    """Import a RiffForge fingerprint export into a StylePack.

    Args:
        path: Path to the RiffForge export JSON file
        name: Optional name for the StylePack (uses export name if not specified)

    Returns:
        StylePack populated with imported data
    """
    path = Path(path)

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    pack_name = name or data.get("name", path.stem)
    pack = StylePack(
        name=pack_name,
        description=data.get("description", f"Imported from {path.name}"),
    )

    pack.reference_count = data.get("source_count", 0)
    pack.total_bars_analyzed = data.get("source_count", 0) * 16  # Estimate

    # Convert rhythm data
    if "rhythm" in data:
        rhythm = data["rhythm"]
        pack.rhythm = RhythmFeatures(
            notes_per_bar=rhythm.get("density_mean", 0.5) * 16,
            rest_ratio=rhythm.get("rest_ratio_mean", 0.3),
            accent_density=0.2,  # Estimate from accent histogram
            run_length_distribution=_convert_weights_to_distribution(
                rhythm.get("burst_length_weights", {})
            ),
        )

        # Store accent histogram for later use
        pack.rhythm.accent_positions = []
        accent_weights = rhythm.get("accent_position_weights", [])
        if accent_weights:
            # Find positions with high accent weight
            threshold = sum(accent_weights) / len(accent_weights)
            pack.rhythm.accent_positions = [
                i for i, w in enumerate(accent_weights) if w > threshold
            ]

    # Convert pitch/interval data
    if "intervals" in data:
        intervals = data["intervals"]
        pack.pitch = PitchFeatures(
            interval_histogram=_convert_weights_to_distribution(
                intervals.get("interval_weights", {})
            ),
        )

    # Convert articulation data
    if "pedal" in data:
        pedal = data["pedal"]
        pack.articulation = ArticulationFeatures(
            palm_mute_ratio=pedal.get("palm_mute_probability", 0.7),
        )

    # Store token distribution for generator use
    if "tokens" in data:
        tokens = data["tokens"]
        pack.token_distribution = tokens.get("token_probs", {})

    # Store raw fingerprints for novelty checking if available
    if "_raw_fingerprints" in data:
        for fp in data["_raw_fingerprints"]:
            fingerprint = _convert_fingerprint_for_novelty(fp)
            pack.reference_fingerprints.append(fingerprint)

    info(f"Imported RiffForge export: {pack.name} ({pack.reference_count} sources)")

    return pack


def _convert_weights_to_distribution(weights: dict) -> dict[int, float]:
    """Convert string-keyed weights to int-keyed distribution."""
    result = {}
    total = sum(weights.values())

    for k, v in weights.items():
        try:
            key = int(k)
            result[key] = v / total if total > 0 else 0.0
        except ValueError:
            pass  # Skip non-integer keys

    return result


def _convert_fingerprint_for_novelty(fp: dict[str, Any]) -> dict[str, Any]:
    """Convert RiffForge fingerprint to RiffFoundry novelty format."""
    result = {
        "notes_per_bar": 0.0,
        "rest_ratio": 0.5,
        "pitch_histogram": {},
        "interval_histogram": {},
        "staccato_ratio": 0.0,
        "palm_mute_ratio": 0.0,
    }

    if "rhythm" in fp:
        rhythm = fp["rhythm"]
        result["rest_ratio"] = rhythm.get("rest_ratio", 0.5)
        density_list = rhythm.get("note_density_per_bar", [])
        if density_list:
            non_zero = [d for d in density_list if d > 0]
            result["notes_per_bar"] = sum(non_zero) / len(non_zero) if non_zero else 0.0

    if "intervals" in fp:
        intervals = fp["intervals"]
        result["interval_histogram"] = intervals.get("interval_hist", {})

    if "harmony" in fp:
        harmony = fp["harmony"]
        result["pitch_histogram"] = harmony.get("pitch_class_hist_rel_tonic", {})

    if "gating" in fp:
        gating = fp["gating"]
        dur_hist = gating.get("duration_class_hist", {})
        result["staccato_ratio"] = dur_hist.get("short", 0.0)

    if "technique" in fp:
        tech = fp["technique"]
        pm = tech.get("palm_mute_ratio")
        result["palm_mute_ratio"] = pm if pm is not None else 0.0

    return result


def load_or_import_stylepack(
    name: str,
    import_path: str | Path | None = None,
) -> StylePack | None:
    """Load a StylePack by name, optionally importing from RiffForge first.

    Args:
        name: StylePack name
        import_path: Optional path to RiffForge export to import

    Returns:
        StylePack if found/imported, None otherwise
    """
    from rifffoundry.utils.paths import get_stylepacks_dir

    pack_path = get_stylepacks_dir() / f"{name}.json"

    # Check if already exists
    if pack_path.exists():
        return StylePack.load(pack_path)

    # Try to import if path provided
    if import_path:
        import_path = Path(import_path)
        if import_path.exists():
            pack = import_riffforge_export(import_path, name)
            pack.save(pack_path)
            return pack

    return None


def list_available_imports(riffforge_path: str | Path) -> list[Path]:
    """List available RiffForge exports in a directory.

    Args:
        riffforge_path: Path to RiffForge exports directory

    Returns:
        List of export JSON file paths
    """
    path = Path(riffforge_path)

    if not path.exists():
        return []

    return list(path.glob("*.json"))

"""RiffFoundry CLI using Typer."""

import json
from pathlib import Path
from random import Random
from typing import Optional

import typer

from rifffoundry import __version__
from rifffoundry.core.models import Song, Preset
from rifffoundry.core.params import SongParams, Slot, TUNING_PRESETS
from rifffoundry.generators.registry import get_default_registry
from rifffoundry.generators.templates import load_default_templates, get_template
from rifffoundry.drums.drums_locked import DrumsLockedGenerator, DrumConfig
from rifffoundry.export.midi_export import export_section_to_midi, export_song_to_midi
from rifffoundry.export.tab_export import TabExporter
from rifffoundry.utils.seed import random_seed

app = typer.Typer(
    name="rifffoundry",
    help="Procedural riff and song generation for modern metal/djent.",
    no_args_is_help=True,
)

gen_app = typer.Typer(help="Generate riffs, sections, or songs.")
app.add_typer(gen_app, name="gen")


def version_callback(value: bool):
    if value:
        typer.echo(f"RiffFoundry v{__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        None, "--version", "-v", callback=version_callback, is_eager=True,
        help="Show version and exit."
    ),
):
    """RiffFoundry - Procedural riff generation by rules, not inspiration."""
    pass


@gen_app.command("riff")
def generate_riff(
    bars: int = typer.Option(4, "--bars", "-b", help="Number of bars"),
    count: int = typer.Option(1, "--count", "-n", help="Number of riffs to generate"),
    seed: Optional[int] = typer.Option(None, "--seed", "-s", help="Random seed for reproducibility"),
    bpm: int = typer.Option(140, "--bpm", help="Tempo in BPM"),
    tuning: str = typer.Option("Drop C", "--tuning", "-t", help="Guitar tuning preset"),
    out: Path = typer.Option(Path("./out"), "--out", "-o", help="Output directory"),
    tab: bool = typer.Option(False, "--tab", help="Also export ASCII tab"),
    role: str = typer.Option("RIFF", "--role", "-r", help="Section role"),
    preset: Optional[str] = typer.Option(None, "--preset", "-p", help="Preset ID (e.g., preset_djent_tension_332)"),
):
    """Generate one or more riffs.

    Examples:
        rifffoundry gen riff --bars 4 --count 8 --seed 123
        rifffoundry gen riff -b 8 -n 10 --bpm 160 --tuning "Drop A"
        rifffoundry gen riff --preset preset_groove_halftime
    """
    out.mkdir(parents=True, exist_ok=True)

    # Use provided seed or generate random
    base_seed = seed if seed is not None else random_seed()

    # Get tuning
    tuning_notes = TUNING_PRESETS.get(tuning, TUNING_PRESETS["Drop C"])

    # Get preset and configure drums
    selected_preset = None
    if preset:
        for p in Preset.builtin_presets():
            if p.preset_id == preset:
                selected_preset = p
                break
        if not selected_preset:
            typer.echo(f"Warning: Preset '{preset}' not found, using default drums", err=True)

    typer.echo(f"Generating {count} riff(s) at {bpm} BPM, {bars} bars...")
    typer.echo(f"Seed: {base_seed}, Tuning: {tuning}")
    if selected_preset:
        typer.echo(f"Preset: {selected_preset.name} (drums: {selected_preset.drum_style})")

    registry = get_default_registry()

    # Configure drum generator from preset
    if selected_preset:
        drum_config = DrumConfig.from_preset(selected_preset)
        drum_gen = DrumsLockedGenerator(drum_config)
    else:
        drum_gen = DrumsLockedGenerator()

    tab_exporter = TabExporter() if tab else None

    for i in range(count):
        riff_seed = base_seed + i
        rng = Random(riff_seed)

        # Create params and slot (include preset_id for generators)
        params = SongParams(
            seed=riff_seed,
            bpm=bpm,
            tuning=tuning_notes,
            preset_id=selected_preset.preset_id if selected_preset else None,
        )
        slot = Slot(role=role, min_bars=bars, max_bars=bars)

        # Generate
        result = registry.generate(params, slot, None, rng)
        if not result:
            typer.echo(f"  [{i+1}] Failed to generate", err=True)
            continue

        section = result.section

        # Add drums
        drum_gen.add_to_section(section, rng)

        # Export MIDI
        midi_path = out / f"riff_{riff_seed:08d}.mid"
        export_section_to_midi(section, bpm, midi_path)

        # Export tab if requested
        if tab_exporter:
            tab_path = out / f"riff_{riff_seed:08d}.txt"
            tab_exporter.export_section(section, tuning_notes, out_path=tab_path)

        # Export metadata
        meta = {
            "seed": riff_seed,
            "bpm": bpm,
            "bars": bars,
            "tuning": tuning,
            "role": role,
            "generator": result.trace.get("generator", "unknown"),
            "trace": result.trace,
        }
        meta_path = out / f"riff_{riff_seed:08d}_meta.json"
        meta_path.write_text(json.dumps(meta, indent=2))

        typer.echo(f"  [{i+1}] Generated: {midi_path.name}")

    typer.echo(f"Done! Output in: {out}")


@gen_app.command("section")
def generate_section(
    role: str = typer.Option("VERSE", "--role", "-r", help="Section role (VERSE, CHORUS, BREAKDOWN, etc.)"),
    bars: int = typer.Option(16, "--bars", "-b", help="Number of bars"),
    seed: Optional[int] = typer.Option(None, "--seed", "-s", help="Random seed"),
    bpm: int = typer.Option(140, "--bpm", help="Tempo in BPM"),
    tuning: str = typer.Option("Drop C", "--tuning", "-t", help="Guitar tuning preset"),
    out: Path = typer.Option(Path("./out"), "--out", "-o", help="Output directory"),
    tab: bool = typer.Option(False, "--tab", help="Also export ASCII tab"),
):
    """Generate a full section with A/B phrasing and drums.

    Examples:
        rifffoundry gen section --role VERSE --bars 16
        rifffoundry gen section --role BREAKDOWN --bars 8 --bpm 120
    """
    out.mkdir(parents=True, exist_ok=True)

    base_seed = seed if seed is not None else random_seed()
    tuning_notes = TUNING_PRESETS.get(tuning, TUNING_PRESETS["Drop C"])

    typer.echo(f"Generating {role} section: {bars} bars at {bpm} BPM...")

    rng = Random(base_seed)
    params = SongParams(seed=base_seed, bpm=bpm, tuning=tuning_notes)
    slot = Slot(role=role, min_bars=bars, max_bars=bars)

    registry = get_default_registry()
    result = registry.generate(params, slot, None, rng)

    if not result:
        typer.echo("Failed to generate section", err=True)
        raise typer.Exit(1)

    section = result.section

    # Add drums
    drum_gen = DrumsLockedGenerator()
    drum_gen.add_to_section(section, rng)

    # Export
    midi_path = out / f"section_{role.lower()}_{base_seed:08d}.mid"
    export_section_to_midi(section, bpm, midi_path)

    if tab:
        tab_path = out / f"section_{role.lower()}_{base_seed:08d}.txt"
        TabExporter().export_section(section, tuning_notes, out_path=tab_path)

    meta = {
        "seed": base_seed,
        "role": role,
        "bpm": bpm,
        "bars": bars,
        "tuning": tuning,
        "trace": result.trace,
    }
    meta_path = out / f"section_{role.lower()}_{base_seed:08d}_meta.json"
    meta_path.write_text(json.dumps(meta, indent=2))

    typer.echo(f"Generated: {midi_path}")
    typer.echo(f"Metadata: {meta_path}")


@gen_app.command("song")
def generate_song(
    template: str = typer.Option("TPL_01", "--template", "-T", help="Structure template ID"),
    seed: Optional[int] = typer.Option(None, "--seed", "-s", help="Random seed"),
    bpm: int = typer.Option(140, "--bpm", help="Tempo in BPM"),
    tuning: str = typer.Option("Drop C", "--tuning", "-t", help="Guitar tuning preset"),
    out: Path = typer.Option(Path("./out"), "--out", "-o", help="Output directory"),
    stems: bool = typer.Option(False, "--stems", help="Export separate MIDI per track"),
):
    """Generate a full song from a structure template.

    Available templates:
        TPL_01        - Standard metal (intro-verse-chorus-breakdown)
        TPL_02        - Extended (with pre-chorus and bridge)
        TPL_03_MINI   - Short riff showcase
        TPL_04_PROG   - Progressive arrangement
        TPL_05_HEAVY  - Breakdown heavy

    Examples:
        rifffoundry gen song --template TPL_01 --seed 12345
        rifffoundry gen song -T TPL_05_HEAVY --bpm 120 --stems
    """
    out.mkdir(parents=True, exist_ok=True)

    base_seed = seed if seed is not None else random_seed()
    tuning_notes = TUNING_PRESETS.get(tuning, TUNING_PRESETS["Drop C"])

    # Get template
    structure = get_template(template)
    if not structure:
        typer.echo(f"Unknown template: {template}", err=True)
        typer.echo("Available templates:")
        for tid in load_default_templates():
            typer.echo(f"  - {tid}")
        raise typer.Exit(1)

    typer.echo(f"Generating song with template '{structure.name}'...")
    typer.echo(f"Seed: {base_seed}, BPM: {bpm}, Tuning: {tuning}")
    typer.echo(f"Structure: {[s.role for s in structure.slots]}")

    rng = Random(base_seed)
    params = SongParams(seed=base_seed, bpm=bpm, tuning=tuning_notes)

    registry = get_default_registry()
    drum_gen = DrumsLockedGenerator()

    # Create song
    song = Song(
        song_id=f"song_{base_seed:08d}",
        name=f"Generated Song {base_seed}",
        seed=base_seed,
        bpm=bpm,
        tuning=tuning_notes,
        structure_template_id=template,
    )

    # Generate each section
    for i, slot in enumerate(structure.slots):
        typer.echo(f"  [{i+1}/{len(structure.slots)}] Generating {slot.role}...")

        section_seed = base_seed + i * 1000
        section_rng = Random(section_seed)
        section_params = params.clone(seed=section_seed)

        result = registry.generate(section_params, slot, None, section_rng)
        if result:
            drum_gen.add_to_section(result.section, section_rng)
            song.add_section(result.section)

    # Export
    if stems:
        stems_dir = out / f"song_{base_seed:08d}_stems"
        export_song_to_midi(song, stems_dir, stems=True)
        typer.echo(f"Exported stems to: {stems_dir}")
    else:
        midi_path = out / f"song_{base_seed:08d}.mid"
        export_song_to_midi(song, midi_path)
        typer.echo(f"Exported: {midi_path}")

    # Metadata
    meta = {
        "song_id": song.song_id,
        "seed": base_seed,
        "bpm": bpm,
        "tuning": tuning,
        "template": template,
        "sections": [
            {"role": s.role.value, "bars": s.bars, "id": s.section_id}
            for s in song.sections
        ],
    }
    meta_path = out / f"song_{base_seed:08d}_meta.json"
    meta_path.write_text(json.dumps(meta, indent=2))

    typer.echo(f"Total bars: {song.total_bars}")
    typer.echo("Done!")


@app.command("presets")
def list_presets():
    """List built-in presets."""
    typer.echo("Built-in Presets:")
    typer.echo("-" * 40)

    for preset in Preset.builtin_presets():
        typer.echo(f"\n{preset.name} ({preset.preset_id})")
        typer.echo(f"  {preset.description}")
        typer.echo(f"  Grouping: {preset.grouping_pattern}")
        typer.echo(f"  Intervals: {preset.interval_set}")
        typer.echo(f"  Tempo: {preset.default_tempo_bpm} BPM")


@app.command("templates")
def list_templates():
    """List song structure templates."""
    typer.echo("Structure Templates:")
    typer.echo("-" * 40)

    for tid, template in load_default_templates().items():
        typer.echo(f"\n{tid}: {template.name}")
        typer.echo(f"  {template.description}")
        roles = [s.role for s in template.slots]
        typer.echo(f"  Structure: {' -> '.join(roles)}")


@app.command("info")
def show_info():
    """Show RiffFoundry information."""
    typer.echo(f"RiffFoundry v{__version__}")
    typer.echo("-" * 40)
    typer.echo("Procedural riff and song generation for modern metal/djent")
    typer.echo()
    typer.echo("Available Tunings:")
    for name in TUNING_PRESETS:
        typer.echo(f"  - {name}")
    typer.echo()
    typer.echo("Commands:")
    typer.echo("  gen riff     - Generate riff ideas")
    typer.echo("  gen section  - Generate a full section")
    typer.echo("  gen song     - Generate a complete song")
    typer.echo("  presets      - List built-in presets")
    typer.echo("  templates    - List song templates")


if __name__ == "__main__":
    app()

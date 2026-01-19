# RiffFoundry

Procedural riff and song generation for modern metal/djent.

**Kill writer's block: generate lots of riff ideas quickly with instant MIDI export.**

## Features

- **Procedural Generation**: Create riffs using rules and patterns, not inspiration
- **Deterministic**: Same seed + parameters = identical output (reproducible)
- **Multiple Generators**: Sidewalk patterns, open chord pulses, djent token cores
- **Drums Locked to Riff**: Drums that reinforce your guitar accents
- **Song Structure Templates**: Generate full songs with intro, verse, chorus, breakdown
- **MIDI Export**: Export to Standard MIDI Files for your DAW
- **ASCII Tab Export**: Quick reference tablature

## Installation

```bash
# Clone the repository
git clone <repo-url>
cd RiffFoundry

# Create virtual environment
python -m venv venv
venv\Scripts\activate  # Windows
# source venv/bin/activate  # Linux/Mac

# Install dependencies
pip install -e .
```

## Quick Start

### Generate Riffs

```bash
# Generate 8 riff ideas
rifffoundry gen riff --bars 4 --count 8

# Generate with specific seed (reproducible)
rifffoundry gen riff -b 4 -n 10 --seed 12345 --bpm 160

# Use different tuning
rifffoundry gen riff --tuning "Drop A" --bars 8
```

### Generate Sections

```bash
# Generate a verse section
rifffoundry gen section --role VERSE --bars 16

# Generate a breakdown
rifffoundry gen section --role BREAKDOWN --bars 8 --bpm 120

# Export with ASCII tab
rifffoundry gen section --role RIFF --bars 8 --tab
```

### Generate Full Songs

```bash
# Generate with standard template
rifffoundry gen song --template TPL_01 --seed 12345

# Breakdown-heavy structure
rifffoundry gen song -T TPL_05_HEAVY --bpm 120

# Export separate stems
rifffoundry gen song --template TPL_02 --stems
```

### List Available Options

```bash
# Show presets
rifffoundry presets

# Show templates
rifffoundry templates

# Show tunings and info
rifffoundry info
```

## Song Templates

| Template | Description |
|----------|-------------|
| `TPL_01` | Standard metal (intro-verse-chorus-breakdown) |
| `TPL_02` | Extended (with pre-chorus and bridge) |
| `TPL_03_MINI` | Short riff showcase |
| `TPL_04_PROG` | Progressive arrangement |
| `TPL_05_HEAVY` | Breakdown heavy |

## Built-in Presets

### Djent Tension 3-3-2
- Grouping: [3,3,2]
- Intervals: Root, minor 2nd, tritone
- Tight, syncopated feel

### Groove Half-Time
- Grouping: [4,4,4,4]
- Intervals: Root, minor 3rd, 4th
- Heavy, stomping groove

### Odd-Group Chaos
- Grouping: [5,5,6]
- Intervals: Chromatic cluster + tritone
- Chaotic, math-metal feel

## Tunings

- Drop C: C2-G2-C3-F3-A3-D4
- Drop A: A1-E2-A2-D3-F#3-B3
- Drop B: B1-F#2-B2-E3-G#3-C#4
- Drop D: D2-A2-D3-G3-B3-E4
- Standard E: E2-A2-D3-G3-B3-E4
- 7-String Drop A
- 8-String Drop E

## Output Files

Each generation creates:
- `riff_SEED.mid` - MIDI file
- `riff_SEED_meta.json` - Metadata with seed, parameters, trace
- `riff_SEED.txt` - ASCII tab (if `--tab` flag used)

## Philosophy

**"Capture first, judge later"**

RiffFoundry generates ideas quickly. Don't edit during generation - export many options, listen later, keep the best. The deterministic seed system means you can always regenerate any riff you liked.

**"Small note pools + strong rhythmic constraints"**

Variety comes from rhythm, not endless note choices. A 3-note pool with a [3,3,2] grouping pattern creates more interesting riffs than 12 notes with no structure.

## Development

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run tests
pytest

# Run specific tests
pytest tests/test_generators.py -v
```

## Project Structure

```
RiffFoundry/
├── src/rifffoundry/
│   ├── core/          # Data models, grid, tokens
│   ├── generators/    # Section generators
│   ├── drums/         # Drum generation
│   ├── export/        # MIDI and tab export
│   ├── cli/           # Command-line interface
│   └── utils/         # Music theory, seeds
├── data/              # User data (presets, takes, exports)
└── tests/             # Test suite
```

## License

MIT

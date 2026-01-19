"""Run comprehensive stress test for locked rhythm."""

from random import Random
from rifffoundry.core.params import SongParams, Slot
from rifffoundry.core.models import EventType
from rifffoundry.generators.sidewalk_pattern import SidewalkPatternGenerator
from rifffoundry.drums.drums_locked import DrumsLockedGenerator
from rifffoundry.export.midi_export import export_section_to_midi

print('Running 1000 seed stress test...')
failures = 0
for seed in range(1000):
    rng = Random(seed)
    params = SongParams()
    slot = Slot(role='VERSE', min_bars=4, max_bars=4)

    gen = SidewalkPatternGenerator()
    result = gen.generate(params, slot, None, rng)
    section = result.section

    drums = DrumsLockedGenerator()
    drums.add_to_section(section, rng)

    gtr = set((e.bar, e.step) for e in section.events if e.track == 'gtr_od_l')
    bass = set((e.bar, e.step) for e in section.events if e.track == 'bass')
    kick = set((e.bar, e.step) for e in section.events if e.track == 'drums' and e.midi_note == 36)

    if bass != gtr:
        failures += 1
        print(f'  Seed {seed}: Bass mismatch')
    if not kick.issubset(gtr):
        failures += 1
        print(f'  Seed {seed}: Kick not subset')

if failures == 0:
    print(f'ALL 1000 TESTS PASSED!')
else:
    print(f'FAILED: {failures} failures')

print()
print('Generating 5 test MIDI files with different patterns...')
for seed in [1001, 1002, 1003, 1004, 1005]:
    rng = Random(seed)
    params = SongParams()
    slot = Slot(role='VERSE', min_bars=4, max_bars=4)

    gen = SidewalkPatternGenerator()
    result = gen.generate(params, slot, None, rng)
    section = result.section

    drums = DrumsLockedGenerator()
    drums.add_to_section(section, rng)

    gtr_count = len([e for e in section.events if e.track == 'gtr_od_l'])
    bass_count = len([e for e in section.events if e.track == 'bass'])
    kick_count = len([e for e in section.events if e.track == 'drums' and e.midi_note == 36])

    print(f'Seed {seed}: Guitar={gtr_count}, Bass={bass_count}, Kick={kick_count}')

    for bar in [1, 2]:
        gtr = ['.' for _ in range(16)]
        kick = ['.' for _ in range(16)]
        for ev in section.events:
            if ev.bar == bar:
                if ev.track == 'gtr_od_l':
                    gtr[ev.step] = 'X'
                elif ev.track == 'drums' and ev.midi_note == 36:
                    kick[ev.step] = 'K'
        print(f'  Bar {bar}: Gtr {"".join(gtr)} | Kick {"".join(kick)}')

    out_path = f'//DS423/homes/pthuriot-ds423/_CLAUDE_CODE_PROJECTS/RiffFoundry/test_locked_{seed}.mid'
    export_section_to_midi(section, 140, out_path)

print()
print('Done! MIDI files exported to RiffFoundry folder.')

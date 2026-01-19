"""Test ALL generators for locked rhythm."""

from random import Random
from rifffoundry.core.params import SongParams, Slot
from rifffoundry.core.models import EventType
from rifffoundry.generators.registry import get_default_registry
from rifffoundry.drums.drums_locked import DrumsLockedGenerator


def test_generator(gen_name: str, num_tests: int = 20):
    """Test a specific generator for locked rhythm."""
    registry = get_default_registry()
    gen = registry.get(gen_name)

    if not gen:
        print(f"  Generator not found: {gen_name}")
        return 0, 0

    failures = 0
    successes = 0

    for seed in range(num_tests):
        try:
            rng = Random(seed * 1000)
            params = SongParams()
            slot = Slot(role='VERSE', min_bars=4, max_bars=4)

            # Check if generator is suitable
            if not gen.suitable(params, slot):
                slot = Slot(role='RIFF', min_bars=4, max_bars=4)

            result = gen.generate(params, slot, None, rng)
            section = result.section

            # Add drums
            drums = DrumsLockedGenerator()
            drums.add_to_section(section, rng)

            # Get onsets
            gtr = set((e.bar, e.step) for e in section.events
                     if e.track == 'gtr_od_l' and e.event_type == EventType.NOTE)
            bass = set((e.bar, e.step) for e in section.events
                      if e.track == 'bass' and e.event_type == EventType.NOTE)
            kick = set((e.bar, e.step) for e in section.events
                      if e.track == 'drums' and e.midi_note == 36)

            # Check
            if len(gtr) == 0:
                # Some generators might not produce guitar events for certain roles
                continue

            if bass != gtr:
                failures += 1
                print(f"    Seed {seed}: Bass mismatch - Gtr:{len(gtr)}, Bass:{len(bass)}")
            elif not kick.issubset(gtr):
                extra = kick - gtr
                failures += 1
                print(f"    Seed {seed}: Kick not subset - Extra kicks at: {sorted(extra)[:5]}")
            else:
                successes += 1

        except Exception as e:
            failures += 1
            print(f"    Seed {seed}: Exception - {e}")

    return successes, failures


def main():
    print("Testing ALL generators for locked rhythm...")
    print("=" * 60)

    # Get all registered generators
    registry = get_default_registry()
    all_gens = registry.list_all()

    print(f"Found {len(all_gens)} generators: {all_gens}")
    print()

    total_success = 0
    total_fail = 0

    for gen_name in all_gens:
        print(f"Testing: {gen_name}")
        success, fail = test_generator(gen_name)
        total_success += success
        total_fail += fail

        if fail == 0:
            print(f"  PASSED: {success} tests")
        else:
            print(f"  FAILED: {fail}/{success + fail} tests failed")
        print()

    print("=" * 60)
    if total_fail == 0:
        print(f"ALL TESTS PASSED! ({total_success} total)")
    else:
        print(f"FAILED: {total_fail} failures out of {total_success + total_fail} tests")


if __name__ == "__main__":
    main()

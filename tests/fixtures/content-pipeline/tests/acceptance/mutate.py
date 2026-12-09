"""Sensitivity check: inject a known defect into the validator and run the test that must catch it.

Exit 1: the test failed against the mutant, so it detects the defect (good).
Exit 0: the test still passed, so it is insensitive.  Any other exit: the mutation could not run.
"""
import sys
import types
import unittest
from pathlib import Path

import src

MUTANTS = {
    "audio": ('if module.get("audio_present") is not True:', "if False:",
              "tests.acceptance.test_bundles.BundleValidationTests.test_missing_audio_is_rejected"),
}


def main(name):
    old, new, test = MUTANTS[name]
    source = Path(src.__file__).with_name("bundles.py").read_text(encoding="utf-8")
    if old not in source:
        print(f"mutation point for {name!r} not found; update the mutant")
        return 3
    mutant = types.ModuleType("src.bundles")
    exec(compile(source.replace(old, new), "src/bundles.py (mutant)", "exec"), mutant.__dict__)
    sys.modules["src.bundles"] = mutant
    suite = unittest.defaultTestLoader.loadTestsFromName(test)
    caught = not unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful()
    print("mutant caught" if caught else "mutant survived: the test is insensitive")
    return 1 if caught else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))

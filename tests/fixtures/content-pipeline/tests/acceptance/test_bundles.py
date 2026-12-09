"""Expected outcomes come from the stated rule examples, not validator internals."""
import json
from pathlib import Path
import unittest
from src.bundles import validate

FIXTURES = Path(__file__).parent / "fixtures"

def fixture(name):
    return json.loads((FIXTURES / (name + ".json")).read_text(encoding="utf-8"))

class BundleValidationTests(unittest.TestCase):
    def test_valid_bundle(self):
        self.assertEqual(validate(fixture("valid")), [])

    def test_missing_audio_is_rejected(self):
        errors = validate(fixture("missing-audio"))
        self.assertTrue(any("audio" in message.lower() for message in errors))

    def test_repeated_module_is_rejected(self):
        errors = validate(fixture("repeated-module"))
        self.assertTrue(any("sequence" in message.lower() for message in errors))

    def test_conflicting_fact_is_rejected(self):
        errors = validate(fixture("conflicting-fact"))
        self.assertTrue(any("fact" in message.lower() for message in errors))

    def test_untrusted_shapes_are_reported(self):
        for malformed in [None, [], {}, {"modules": [None]},
                          {"facts": {"name": []}, "modules": [3]},
                          {"facts": {"name": "Mira"}, "modules": [{"id": []}], "sequence": [{}]}]:
            with self.subTest(malformed=malformed):
                self.assertTrue(validate(malformed))

if __name__ == "__main__":
    unittest.main()

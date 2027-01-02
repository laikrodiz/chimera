"""Signal only for an extra launch at identical test inputs after a new observation."""
from test_notes225 import SnapshotNotes225

if __name__ == "__main__":
    case = SnapshotNotes225()
    try:
        case.setUp()
        case._setup_snapshot_with_manual_note(reviewed=False)
        g = case.g
        case._observe("pass", "Checked first edition")
        case.assertIn("REQUEST VERIFIED", g.cli("finish", "T-A"))
        case.assertEqual(g.calls(), 1)
        g.put("docs/guide.md", "Guide version two.\n")
        case._observe("pass", "Checked second edition")
        case.assertIn("REQUEST VERIFIED", g.cli("finish", "T-A"))
        if g.calls() > 1:
            print("CHIMERA_REGRESSION AC-1")
            raise SystemExit(1)
    finally:
        case.doCleanups()

"""Signal only if the real joint command ran despite the failed last task."""
from test_order225 import Order

if __name__ == "__main__":
    case = Order()
    try:
        case.setUp()
        case.request()
        case.flag("own-c.fail")
        out, calls = case.finish(ok=False)
        case.assertIn("own-c found a defect", str(case.report("T-C")))
        case.assertEqual(calls.count("own-c"), 1)
        if "whole" in calls:
            print("CHIMERA_REGRESSION AC-1")
            raise SystemExit(1)
    finally:
        case.doCleanups()

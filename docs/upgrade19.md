# Upgrading to Chimera 1.9

Chimera 1.9 changes how the **local software bug route** verifies a repair. Ordinary project tests, direct changes, other project types and GitHub branch approval rules keep their existing interfaces.

## Before you upgrade

1. Finish active plans with the version that created them. Keep their evidence with the project. Existing reports do not contain the new failure signals.
2. Test the upgrade on a copy. Set `PACKAGE` to the directory containing the new `tools/chimera.py`. Use Python 3.10 or later with PyYAML 6. From the project root run

```sh
python3 "$PACKAGE/tools/chimera.py" --root . init --upgrade
python3 .chimera/chimera.py --version
python3 .chimera/chimera.py doctor
```

3. Before the next bug plan, update the commands that supply regression evidence. Keep your usual unit and integration test commands. Add a focused check if the existing test runner cannot report the specific defect. Set the command's `covers` to the files it actually exercises.

## Show which behavior failed

Earlier local bug plans could count an unrelated exit code of 1 as a successful reproduction. In 1.9 a passing control must exit 0 without a failure signal. When restoring a changed file brings back the original problem, the test must exit 1 and print exactly one signal on its own final line. Use the actual criterion ID. For example, a test for `AC-1` might contain

```python
actual = remaining(7, 7)
if actual != 0:
    print("CHIMERA_REGRESSION AC-1")
    raise SystemExit(1)
```

Only emit this signal at the behavioral assertion. Leave unrelated errors unmarked. Do not wrap all failing tests in a generic signal. The engine can validate the signal, the criterion and the exit status. The test author and reviewer must check that the assertion measures the requested behavior.

If you also change supporting files such as an archive or packaging script, use a separate automated criterion with `proves: [integrity]` and its own command. For example, a confirmed archive mismatch for `AC-2` must print `CHIMERA_INTEGRITY AC-2` and exit 1. If your behavioral test uses the archive, rebuild it from the restored source in the temporary copy before exercising the behavior. A package mismatch cannot stand in for the regression signal.

Each changed deliverable still needs a restoration check. Each regression criterion must detect a behavior failure on at least one restoration. A successful isolated control is reused for the same check within one task's current `finish` only. Each restoration gets a separate temporary directory. Repeating `finish` runs the controls again.

## Reviews and live trials

Reviewers can start with the changed files, relevant test paths and per-criterion proof in the [review packet](../.agents/skills/chimera/references/cli.md#evidence-and-reviews). File hints are optional. Inspect the tests and all omitted material. The approval policy and the requirement for independent software assertions are unchanged.

If a live trial is part of the request, add `proves: [live]` to a manual criterion with the applicable request lines. Use the existing observation workflow. Use `role: product-owner` if the user must sign off. When a live trial is a separate later milestone, report the project checks now and track the trial separately. A verified software build does not by itself establish that an external service accepted the change.

If a parent project has a separate tracking policy, keep the parent entry and its required fields. Link it to the Chimera task and evidence. No automatic changes are made to other tracking systems or their permissions.

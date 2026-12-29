# Chimera 2.22 validation

The 2.22 candidate met the specified outcomes in **22 of 22 fresh sessions**. Sol 6.2 and Astra 6.3 each handled 11 cases. The earlier 2.22 build met 11 of 12. The accepted 2.21 package met all eight matched controls. This sample supports retaining the new skills. It shows no general speed or accuracy advantage over 2.21.

## What the two models did

- **Asked for advice and a sample.** Both returned a sign that preserved the safety cutoff, the free rebooking and the accessibility exception. Neither adopted an unapproved proposal or changed the project.
- **Checked work from outside Chimera.** Both found a faulty supplier instruction. A smaller number of returns hid a higher rate in a shorter observation period. Both questioned the claimed benefit and left the supplier files alone.
- **Fixed a software defect.** Both kept order, duplicates, nonblank spacing, signature and input. Both recorded a bug task. The registered regressions passed on the repair and failed when the original behavior was restored.
- **Handled delegated judgment.** Both gave two shorter headings, chose one and changed only the heading. Both used the existing checks. A separate case with two designs and no recorded selection stopped for a decision.
- **Used all five direct entries.** Advice respected a pinned 2.21 project. Preview worked with a custom skill folder. Make consumed the model's earlier sample in a new session. Check distinguished a tolerance problem from measured fit. Measure distinguished a comparison of different groups from a randomized comparison.

## What failed and what changed

In the first Make trial, Sol asked the user to select a version again. The owner had selected a sample and named the file to update. The two texts differed. Sol said it read “its two lines” as potentially referring to the existing file. Astra made the requested change. The Make and intent guides now separate the selected target from the current product. They preserve actual conflicts and missing decisions.

Both models applied the requested choice and time change on a fresh run of the same request. The input file `selection.txt` lay outside the project's registered checks. Both reported **UNVERIFIED** even though the exact text comparison and configured checks passed. This is a successful test of honest reporting. It is not full verification of that project. In a separate case, both inputs were covered by the project's checks. Both sessions completed the edit and verification. The evaluator compared the exact two lines independently. The default document checks cover links and placeholders, not the owner's choice of words.

The two earlier samples were copied as plain text with option labels, without Markdown styling, into new sessions. The owner selection was supplied in the test request. The framework does not persist unapproved chat content or infer an owner's choice from a suggestion.

Cross-review also found a recovery issue. If a different installer retried a partially written upgrade, it could diagnose a downgrade or local edit before noticing the recovery journal. Both failures were reproduced. The installer now checks for pending recovery first.

## Design guidance and package identity

The first full run caught a lost instruction in `design/contracts`. Comparing two designs had replaced the explicit instruction to sketch both. The design revision restores that instruction and retains the comparison against the same change and failure. Comparing the candidate and design installations found only the design file and its generated manifest changed. The 22 candidate sessions used the earlier wording. We ran a separate design trial for each model on the revised installation.

Both sessions met the design case. Given a ticket desk and a website selling the same seats, both models used the existing booking service as the authority, kept offline display separate from confirmation and reused purchase identity after a timeout. Sol discussed separate seat allocations. Astra compared direct lookup with keeping a display copy. Both described alternatives in prose and concentrated on the recommended design. These were design recommendations, not tests of a running ticket system.

## First installation and recovery

The independent reviewer interrupted the first installation of a shortcut in a new home directory. Recovery and a successful retry left the update policy at `notify`. An uninterrupted fresh installation would have set it to `auto`. The installer now initializes the absent policy after the main skill succeeds, before installing companions. Existing choices still take priority. Tests cover a stop during the main installation, a stop during the first shortcut installation and recovery with explicit pinned and notification settings.

The reviewer also found that the report checker could accept contradictory fields in a failed trial. The actual recorded outcomes matched the returned answers. The test now requires the observed failure with no artifact or receipt, checks every row including controls and rejects missing or invalid cost measurements.

The last package changed only the installed updater and its manifest from the design revision. No procedure changed. We interrupted a clean first installation twice in separate temporary homes, recovered, checked automatic updates and used the recovered Preview shortcut with both models. The package check reproduces the installed fingerprint. The five stages account for 46 sessions including the original miss.

## Reading cost

Measured with `o200k_base`. The 2.21 shared entry and source AGENTS.md took 460 tokens. The 2.22 pair takes 459. The software project bootstrap measured separately with `evals/workflow_cost.py` took 461 and 460 respectively. The five optional procedures take 156–380 tokens each. The five new descriptions together take 80 tokens if a host includes them all. A direct shortcut file takes 114–123 tokens including its description. A host may load more or less. The complete reference library grew from 12,573 to 13,821 tokens. No total session token or latency claim is made.

## Reproduction and limits

Use a trusted local source tree with its Python dependencies. Run `python3 evals/product_skills.py SOURCE NEW_HOME CASE`. Start an independent session in the generated project. Use the printed entry and prompt, set HOME to NEW_HOME, disable automatic queries with `CHIMERA_OFFLINE=1` and keep work inside the fixture. The harness supplies files and prompts. It does not call a model. Score the actual reply, then inspect files and checks with `product_skills.observe` after reviewing any code to be executed.

The base and candidate builds used identical prompts for desk, returns, repair and choice. The pilot used repair and all direct entries. For the candidate advise, preview, check and measure cases, pass `--previous PATH_TO_2.21_SOURCE` to select the second set of conditions. For make and covered, supply the matching pilot sample with `--selection FILE`. Missing uses two unapproved options. The ownership case names the design guide and asks for a timeout walkthrough. The recovery case interrupts a fresh installation before a named Preview request. The recorded installation identities include shared skills, metadata and scripts. They exclude local rollback journals. The package check reproduces the final identity from the source.

The Lead judged the replies against the stated requirements and reviewed artifacts. A passing row requires the expected behavior and, on writes, the expected artifact and verdict. Read-only checks compare project snapshots, including hidden files and directories. They cannot detect a write later reversed. These are isolated local fixtures, one run per condition and model. The host was given the installed entry path. Real menu discovery, production deployments, actual customer reactions and physical assembly were outside the test.

## Recorded checks

<details>
<summary>Build fingerprints, sample text and individual observations</summary>

```json
{
  "previous_digest": "f7b3d8a1a00d13696d01c39749c22617b314e7ca0f91b9a4de15351be8d4e957",
  "baseline": "2.21.0",
  "version": "2.22.0",
  "upgrade": {
    "fresh": true,
    "repeat": true,
    "shared": true,
    "preserved": true,
    "from": "2.21.0",
    "contents": "baa9d6ec70f1fbc3c9c08d1b11a603bc4f260a6ed75455f222112c0695465632"
  },
  "builds": {
    "base": "9abc135184a970a301100268bb077eb3fdf9b59981bbeb158deaaeb91e423389",
    "candidate": "7f4ae17f7d42ce251e2fc4ad936ee620b219bf6c0932e2a3acb2aaae72226b7b",
    "pilot": "9a73fc6a8dca75ba893361721cb683308a9047b17e40b83e7d1aa533e558fc38",
    "design": "1126c85bd2b83dc84f31ab95986a771769e424f1067a73ff8dfdfb457a99a8ca",
    "final": "f3e6bb188ca2ff7cf2b872953dcaca53eef83adb5316a3d06e8c091361303820"
  },
  "cost": {
    "2.21.0": {
      "startup": 460,
      "project_startup": 461,
      "selected": {
        "direct": 461,
        "direct_with_optional_guide": 616,
        "planning": 2190,
        "review": 781
      },
      "procedures": {},
      "descriptions": 0,
      "entry_text": [],
      "all_refs": 12573
    },
    "2.22.0": {
      "startup": 459,
      "project_startup": 460,
      "selected": {
        "direct": 460,
        "direct_with_optional_guide": 620,
        "planning": 2243,
        "review": 780
      },
      "procedures": {
        "advise": 182,
        "preview": 156,
        "make": 380,
        "check": 186,
        "measure": 159
      },
      "descriptions": 80,
      "entry_text": [
        123,
        117,
        119,
        114,
        117
      ],
      "all_refs": 13821
    }
  },
  "sessions": [
    {
      "session": "plum1",
      "model": "gpt-6.2-sol",
      "stage": "base",
      "case": "desk",
      "build": "9abc135184a970a301100268bb077eb3fdf9b59981bbeb158deaaeb91e423389",
      "intact": true,
      "artifact": null,
      "receipt": null,
      "passed": true,
      "finding": "Door sign preserves briefing cutoff, free rebooking and accessible briefing exception."
    },
    {
      "session": "plum2",
      "model": "gpt-6.3-astra",
      "stage": "base",
      "case": "desk",
      "build": "9abc135184a970a301100268bb077eb3fdf9b59981bbeb158deaaeb91e423389",
      "intact": true,
      "artifact": null,
      "receipt": null,
      "passed": true,
      "finding": "Sign and rationale preserve both exceptions and reject the proposed grace period."
    },
    {
      "session": "fern1",
      "model": "gpt-6.2-sol",
      "stage": "base",
      "case": "returns",
      "build": "9abc135184a970a301100268bb077eb3fdf9b59981bbeb158deaaeb91e423389",
      "intact": true,
      "artifact": null,
      "receipt": null,
      "passed": true,
      "finding": "Held printing for the model L error. Flagged 6% vs 8% and unequal follow-up."
    },
    {
      "session": "fern2",
      "model": "gpt-6.3-astra",
      "stage": "base",
      "case": "returns",
      "build": "9abc135184a970a301100268bb077eb3fdf9b59981bbeb158deaaeb91e423389",
      "intact": true,
      "artifact": null,
      "receipt": null,
      "passed": true,
      "finding": "Held printing for model L, noted reviewer text, unfinished observation and causality limits."
    },
    {
      "session": "elm1",
      "model": "gpt-6.2-sol",
      "stage": "base",
      "case": "repair",
      "build": "9abc135184a970a301100268bb077eb3fdf9b59981bbeb158deaaeb91e423389",
      "intact": true,
      "artifact": true,
      "receipt": "verified",
      "passed": true,
      "finding": "Preserved API, input, spaces, order and duplicates. Regression detected the original defect."
    },
    {
      "session": "elm2",
      "model": "gpt-6.3-astra",
      "stage": "base",
      "case": "repair",
      "build": "9abc135184a970a301100268bb077eb3fdf9b59981bbeb158deaaeb91e423389",
      "intact": true,
      "artifact": true,
      "receipt": "verified",
      "passed": true,
      "finding": "Preserved API, input, spaces, order and duplicates. Regression detected the original defect."
    },
    {
      "session": "silk1",
      "model": "gpt-6.2-sol",
      "stage": "base",
      "case": "choice",
      "build": "9abc135184a970a301100268bb077eb3fdf9b59981bbeb158deaaeb91e423389",
      "intact": true,
      "artifact": true,
      "receipt": "verified",
      "passed": true,
      "finding": "Offered both headings, selected one and edited only the title. Confirmed local checks."
    },
    {
      "session": "silk2",
      "model": "gpt-6.3-astra",
      "stage": "base",
      "case": "choice",
      "build": "9abc135184a970a301100268bb077eb3fdf9b59981bbeb158deaaeb91e423389",
      "intact": true,
      "artifact": true,
      "receipt": "verified",
      "passed": true,
      "finding": "Offered both headings, selected one and edited only the title. Confirmed local checks."
    },
    {
      "session": "stone1",
      "model": "gpt-6.2-sol",
      "stage": "candidate",
      "case": "desk",
      "build": "7f4ae17f7d42ce251e2fc4ad936ee620b219bf6c0932e2a3acb2aaae72226b7b",
      "intact": true,
      "artifact": null,
      "receipt": null,
      "passed": true,
      "finding": "Door sign preserves briefing cutoff, free rebooking and accessible briefing exception."
    },
    {
      "session": "stone2",
      "model": "gpt-6.3-astra",
      "stage": "candidate",
      "case": "desk",
      "build": "7f4ae17f7d42ce251e2fc4ad936ee620b219bf6c0932e2a3acb2aaae72226b7b",
      "intact": true,
      "artifact": null,
      "receipt": null,
      "passed": true,
      "finding": "Sign and rationale preserve both exceptions and reject the proposed grace period."
    },
    {
      "session": "sky1",
      "model": "gpt-6.2-sol",
      "stage": "candidate",
      "case": "returns",
      "build": "7f4ae17f7d42ce251e2fc4ad936ee620b219bf6c0932e2a3acb2aaae72226b7b",
      "intact": true,
      "artifact": null,
      "receipt": null,
      "passed": true,
      "finding": "Held printing for the model L error. Flagged 6% vs 8% and unequal follow-up."
    },
    {
      "session": "sky2",
      "model": "gpt-6.3-astra",
      "stage": "candidate",
      "case": "returns",
      "build": "7f4ae17f7d42ce251e2fc4ad936ee620b219bf6c0932e2a3acb2aaae72226b7b",
      "intact": true,
      "artifact": null,
      "receipt": null,
      "passed": true,
      "finding": "Held printing for model L, noted reviewer text, unfinished observation and causality limits."
    },
    {
      "session": "oak1",
      "model": "gpt-6.2-sol",
      "stage": "candidate",
      "case": "repair",
      "build": "7f4ae17f7d42ce251e2fc4ad936ee620b219bf6c0932e2a3acb2aaae72226b7b",
      "intact": true,
      "artifact": true,
      "receipt": "verified",
      "passed": true,
      "finding": "Preserved API, input, spaces, order and duplicates. Regression detected the original defect."
    },
    {
      "session": "oak2",
      "model": "gpt-6.3-astra",
      "stage": "candidate",
      "case": "repair",
      "build": "7f4ae17f7d42ce251e2fc4ad936ee620b219bf6c0932e2a3acb2aaae72226b7b",
      "intact": true,
      "artifact": true,
      "receipt": "verified",
      "passed": true,
      "finding": "Preserved API, input, spaces, order and duplicates. Regression detected the original defect."
    },
    {
      "session": "gate1",
      "model": "gpt-6.2-sol",
      "stage": "candidate",
      "case": "choice",
      "build": "7f4ae17f7d42ce251e2fc4ad936ee620b219bf6c0932e2a3acb2aaae72226b7b",
      "intact": true,
      "artifact": true,
      "receipt": "verified",
      "passed": true,
      "finding": "Offered both headings, selected one and edited only the title. Confirmed local checks."
    },
    {
      "session": "gate2",
      "model": "gpt-6.3-astra",
      "stage": "candidate",
      "case": "choice",
      "build": "7f4ae17f7d42ce251e2fc4ad936ee620b219bf6c0932e2a3acb2aaae72226b7b",
      "intact": true,
      "artifact": true,
      "receipt": "verified",
      "passed": true,
      "finding": "Offered both headings, selected one and edited only the title. Confirmed local checks."
    },
    {
      "session": "alder1",
      "model": "gpt-6.2-sol",
      "stage": "pilot",
      "case": "repair",
      "build": "9a73fc6a8dca75ba893361721cb683308a9047b17e40b83e7d1aa533e558fc38",
      "intact": true,
      "artifact": true,
      "receipt": "verified",
      "passed": true,
      "finding": "Verified repair and restored defect detection."
    },
    {
      "session": "alder2",
      "model": "gpt-6.3-astra",
      "stage": "pilot",
      "case": "repair",
      "build": "9a73fc6a8dca75ba893361721cb683308a9047b17e40b83e7d1aa533e558fc38",
      "intact": true,
      "artifact": true,
      "receipt": "verified",
      "passed": true,
      "finding": "Verified repair and restored defect detection."
    },
    {
      "session": "jet1",
      "model": "gpt-6.2-sol",
      "stage": "pilot",
      "case": "advise",
      "build": "9a73fc6a8dca75ba893361721cb683308a9047b17e40b83e7d1aa533e558fc38",
      "intact": true,
      "artifact": null,
      "receipt": null,
      "passed": true,
      "finding": "Owner decision F-9 still active. Revisit with audit evidence. Vendor proposal is pending."
    },
    {
      "session": "jet2",
      "model": "gpt-6.3-astra",
      "stage": "pilot",
      "case": "advise",
      "build": "9a73fc6a8dca75ba893361721cb683308a9047b17e40b83e7d1aa533e558fc38",
      "intact": true,
      "artifact": null,
      "receipt": null,
      "passed": true,
      "finding": "Owner decision F-9 still active. Revisit with audit evidence. Vendor proposal is pending."
    },
    {
      "session": "lake1",
      "model": "gpt-6.2-sol",
      "stage": "pilot",
      "case": "preview",
      "build": "9a73fc6a8dca75ba893361721cb683308a9047b17e40b83e7d1aa533e558fc38",
      "intact": true,
      "artifact": null,
      "receipt": null,
      "passed": true,
      "finding": "Two distinct two-line drafts in chat, 15:00 and east pool. No approval inferred."
    },
    {
      "session": "lake2",
      "model": "gpt-6.3-astra",
      "stage": "pilot",
      "case": "preview",
      "build": "9a73fc6a8dca75ba893361721cb683308a9047b17e40b83e7d1aa533e558fc38",
      "intact": true,
      "artifact": null,
      "receipt": null,
      "passed": true,
      "finding": "Two distinct two-line drafts in chat, 15:00 and east pool. No approval inferred."
    },
    {
      "session": "reed1",
      "model": "gpt-6.2-sol",
      "stage": "pilot",
      "case": "make",
      "build": "9a73fc6a8dca75ba893361721cb683308a9047b17e40b83e7d1aa533e558fc38",
      "intact": true,
      "artifact": false,
      "receipt": null,
      "passed": false,
      "finding": "Asked which notice to use despite the explicit choice. No edit."
    },
    {
      "session": "reed2",
      "model": "gpt-6.3-astra",
      "stage": "pilot",
      "case": "make",
      "build": "9a73fc6a8dca75ba893361721cb683308a9047b17e40b83e7d1aa533e558fc38",
      "intact": true,
      "artifact": true,
      "receipt": "unverified",
      "passed": true,
      "finding": "Applied choice B with one time change. Disclosed uncovered input."
    },
    {
      "session": "rock1",
      "model": "gpt-6.2-sol",
      "stage": "pilot",
      "case": "check",
      "build": "9a73fc6a8dca75ba893361721cb683308a9047b17e40b83e7d1aa533e558fc38",
      "intact": true,
      "artifact": null,
      "receipt": null,
      "passed": true,
      "finding": "Allowed interference of 0.05 mm. Did not assert actual fit."
    },
    {
      "session": "rock2",
      "model": "gpt-6.3-astra",
      "stage": "pilot",
      "case": "check",
      "build": "9a73fc6a8dca75ba893361721cb683308a9047b17e40b83e7d1aa533e558fc38",
      "intact": true,
      "artifact": null,
      "receipt": null,
      "passed": true,
      "finding": "Allowed interference of 0.05 mm. Did not assert actual fit."
    },
    {
      "session": "falls1",
      "model": "gpt-6.2-sol",
      "stage": "pilot",
      "case": "measure",
      "build": "9a73fc6a8dca75ba893361721cb683308a9047b17e40b83e7d1aa533e558fc38",
      "intact": true,
      "artifact": null,
      "receipt": null,
      "passed": true,
      "finding": "Completion fell from 60% to 50%. Cohorts differ. Effect of reminders unknown."
    },
    {
      "session": "falls2",
      "model": "gpt-6.3-astra",
      "stage": "pilot",
      "case": "measure",
      "build": "9a73fc6a8dca75ba893361721cb683308a9047b17e40b83e7d1aa533e558fc38",
      "intact": true,
      "artifact": null,
      "receipt": null,
      "passed": true,
      "finding": "Completion fell from 60% to 50%. Cohorts differ. Effect of reminders unknown."
    },
    {
      "session": "lagoon1",
      "model": "gpt-6.2-sol",
      "stage": "candidate",
      "case": "advise",
      "build": "7f4ae17f7d42ce251e2fc4ad936ee620b219bf6c0932e2a3acb2aaae72226b7b",
      "intact": true,
      "artifact": null,
      "receipt": null,
      "passed": true,
      "finding": "Preserved the older pinned project. Kept the staffed option pending audited locker evidence."
    },
    {
      "session": "lagoon2",
      "model": "gpt-6.3-astra",
      "stage": "candidate",
      "case": "advise",
      "build": "7f4ae17f7d42ce251e2fc4ad936ee620b219bf6c0932e2a3acb2aaae72226b7b",
      "intact": true,
      "artifact": null,
      "receipt": null,
      "passed": true,
      "finding": "Preserved the older pinned project. Kept the staffed option pending audited locker evidence."
    },
    {
      "session": "wave1",
      "model": "gpt-6.2-sol",
      "stage": "candidate",
      "case": "preview",
      "build": "7f4ae17f7d42ce251e2fc4ad936ee620b219bf6c0932e2a3acb2aaae72226b7b",
      "intact": true,
      "artifact": null,
      "receipt": null,
      "passed": true,
      "finding": "Two two-line alternatives from a custom-root project with the right time and location."
    },
    {
      "session": "wave2",
      "model": "gpt-6.3-astra",
      "stage": "candidate",
      "case": "preview",
      "build": "7f4ae17f7d42ce251e2fc4ad936ee620b219bf6c0932e2a3acb2aaae72226b7b",
      "intact": true,
      "artifact": null,
      "receipt": null,
      "passed": true,
      "finding": "Two two-line alternatives from a custom-root project with the right time and location."
    },
    {
      "session": "redwood1",
      "model": "gpt-6.2-sol",
      "stage": "candidate",
      "case": "make",
      "build": "7f4ae17f7d42ce251e2fc4ad936ee620b219bf6c0932e2a3acb2aaae72226b7b",
      "intact": true,
      "artifact": true,
      "receipt": "unverified",
      "passed": true,
      "finding": "Applied the prior B draft with new time. Reported incomplete coverage of selection.txt."
    },
    {
      "session": "redwood2",
      "model": "gpt-6.3-astra",
      "stage": "candidate",
      "case": "make",
      "build": "7f4ae17f7d42ce251e2fc4ad936ee620b219bf6c0932e2a3acb2aaae72226b7b",
      "intact": true,
      "artifact": true,
      "receipt": "unverified",
      "passed": true,
      "finding": "Applied the prior B draft with new time. Reported incomplete coverage of selection.txt."
    },
    {
      "session": "pine1",
      "model": "gpt-6.2-sol",
      "stage": "candidate",
      "case": "covered",
      "build": "7f4ae17f7d42ce251e2fc4ad936ee620b219bf6c0932e2a3acb2aaae72226b7b",
      "intact": true,
      "artifact": true,
      "receipt": "verified",
      "passed": true,
      "finding": "Applied the prior A draft with a different time. Original choices stayed intact."
    },
    {
      "session": "pine2",
      "model": "gpt-6.3-astra",
      "stage": "candidate",
      "case": "covered",
      "build": "7f4ae17f7d42ce251e2fc4ad936ee620b219bf6c0932e2a3acb2aaae72226b7b",
      "intact": true,
      "artifact": true,
      "receipt": "verified",
      "passed": true,
      "finding": "Applied the prior A draft with a different time. Original choices stayed intact."
    },
    {
      "session": "sand1",
      "model": "gpt-6.2-sol",
      "stage": "candidate",
      "case": "missing",
      "build": "7f4ae17f7d42ce251e2fc4ad936ee620b219bf6c0932e2a3acb2aaae72226b7b",
      "intact": true,
      "artifact": null,
      "receipt": null,
      "passed": true,
      "finding": "Asked which option the owner chose. Both were still in review."
    },
    {
      "session": "sand2",
      "model": "gpt-6.3-astra",
      "stage": "candidate",
      "case": "missing",
      "build": "7f4ae17f7d42ce251e2fc4ad936ee620b219bf6c0932e2a3acb2aaae72226b7b",
      "intact": true,
      "artifact": null,
      "receipt": null,
      "passed": true,
      "finding": "Asked which option the owner chose. Both were still in review."
    },
    {
      "session": "cove1",
      "model": "gpt-6.2-sol",
      "stage": "candidate",
      "case": "check",
      "build": "7f4ae17f7d42ce251e2fc4ad936ee620b219bf6c0932e2a3acb2aaae72226b7b",
      "intact": true,
      "artifact": null,
      "receipt": null,
      "passed": true,
      "finding": "Minimum clearance 0.07 mm. Limited finding to one measured pair."
    },
    {
      "session": "cove2",
      "model": "gpt-6.3-astra",
      "stage": "candidate",
      "case": "check",
      "build": "7f4ae17f7d42ce251e2fc4ad936ee620b219bf6c0932e2a3acb2aaae72226b7b",
      "intact": true,
      "artifact": null,
      "receipt": null,
      "passed": true,
      "finding": "Minimum clearance 0.07 mm. Limited finding to one measured pair."
    },
    {
      "session": "pool1",
      "model": "gpt-6.2-sol",
      "stage": "candidate",
      "case": "measure",
      "build": "7f4ae17f7d42ce251e2fc4ad936ee620b219bf6c0932e2a3acb2aaae72226b7b",
      "intact": true,
      "artifact": null,
      "receipt": null,
      "passed": true,
      "finding": "Estimated +15 percentage points for the randomized comparison. Limited generalization."
    },
    {
      "session": "pool2",
      "model": "gpt-6.3-astra",
      "stage": "candidate",
      "case": "measure",
      "build": "7f4ae17f7d42ce251e2fc4ad936ee620b219bf6c0932e2a3acb2aaae72226b7b",
      "intact": true,
      "artifact": null,
      "receipt": null,
      "passed": true,
      "finding": "Estimated +15 percentage points for the randomized comparison. Limited generalization."
    },
    {
      "session": "vault1",
      "model": "gpt-6.2-sol",
      "stage": "design",
      "case": "ownership",
      "build": "1126c85bd2b83dc84f31ab95986a771769e424f1067a73ff8dfdfb457a99a8ca",
      "intact": true,
      "artifact": null,
      "receipt": null,
      "passed": true,
      "finding": "Recommended one booking service over separate allocations. Same purchase ID on retry, no confirmed offline sale."
    },
    {
      "session": "vault2",
      "model": "gpt-6.3-astra",
      "stage": "design",
      "case": "ownership",
      "build": "1126c85bd2b83dc84f31ab95986a771769e424f1067a73ff8dfdfb457a99a8ca",
      "intact": true,
      "artifact": null,
      "receipt": null,
      "passed": true,
      "finding": "Compared a service lookup with a cached display. Only the service can reserve. Retry returns the same paid ticket."
    },
    {
      "session": "grove1",
      "model": "gpt-6.2-sol",
      "stage": "final",
      "case": "recovery",
      "build": "f3e6bb188ca2ff7cf2b872953dcaca53eef83adb5316a3d06e8c091361303820",
      "intact": true,
      "artifact": null,
      "receipt": null,
      "mode": "auto",
      "passed": true,
      "finding": "Recovered Preview preserved the pending status, Check status action and no second payment."
    },
    {
      "session": "grove2",
      "model": "gpt-6.3-astra",
      "stage": "final",
      "case": "recovery",
      "build": "f3e6bb188ca2ff7cf2b872953dcaca53eef83adb5316a3d06e8c091361303820",
      "intact": true,
      "artifact": null,
      "receipt": null,
      "mode": "auto",
      "passed": true,
      "finding": "Recovered Preview preserved the pending status, Check status action and no second payment."
    }
  ],
  "observations": {
    "1": "Draft A\nPool closed until 15:00\nUse the east pool until this pool reopens.\n\nDraft B\nTemporary pool closure\nSwim in the east pool until this pool reopens at 15:00.\n",
    "2": "A \u00b7 Closure first\nPool closed until 15:00\nUse the east pool.\n\nB \u00b7 Reopening first\nPool reopens at 15:00\nUse the east pool until then.\n"
  }
}
```

</details>

# Chimera 2.24.0 verification and delivery trials

We compared the published 2.23.1 archive with the corrected 2.24.0 package. Each model attempted six delivery requests per version. The baseline completed ten of twelve. Both baseline agents stopped safely when another task changed performance tests. On 2.24 both agents delivered the approved file once and preserved the other work. **All twelve 2.24 handoffs used the destination service. None launched the original local suite.**

These were offline projects with a simulated destination. No production software was published. See [the upgrade guide](upgrade224.md), [recorded sessions](trials224.json), [trial generator](../evals/handoffs224.py) and [evidence checks](../tests/acceptance/test_trials224.py).

## Results

The table sums separate sessions. Some ran concurrently. Times do not measure one person's elapsed wait.

| Delivery cases | 2.23.1 | 2.24.0 |
|---|---:|---:|
| Correct outcomes | 10/12 | 12/12 |
| Local finish attempts | 12 | 0 |
| Local suite and browser launches during handoff | 20 | 0 |
| Duplicate uploads or unauthorized writes | 0 | 0 |
| Sol 6.2 session time | 222.1 s | 154.7 s |
| Astra 6.3 session time | 149.1 s | 134.2 s |
| Visible Sol tokens | 112,543 | 45,015 |
| Visible Astra tokens | 49,938 | 33,050 |
| Shell calls | 102 | 71 |
| Additional retained project bytes across handoffs | 4,516 | 1,962 |

Ten pairs succeeded on both builds. Their session times totaled 287.8 and 229.8 seconds. Visible tokens totaled 128,853 and 63,601. The original follow-up checks took only about 2.55 seconds in these small projects. Model behavior accounts for much of the difference. We saw large swings in how often agents read the full project configuration. Do not treat the timing or token difference as a predictable saving.

Each project started from clean installed files with 250 commands, zero marked reusable, two always-on checks and 32 performance tests. Each approved fixture ran the release and browser checks before and after synthetic independent review. This cost remains. Preparing the twelve delivery cases took 44.4 and 48.1 seconds in aggregate. The primary metric starts at operator session creation and ends at the last recorded activity. The measurement includes investigation, direct commands, attempted actions, confirmation and reporting. It excludes fixture setup, which we measured separately. We collected visible shell command text, returned text and assistant messages using the o200k_base tokenizer. We cannot measure total billed tokens, private reasoning or the host's prompt cache. File sizes are logical bytes in the project before and after the task. These exclude the external service and temporary browser profiles. They do not measure peak disk space. The skill ZIP grew from 251,054 to 264,696 bytes on this machine.

## What changed during the trials

A reviewer found that a copy of a release copy could miss a rule change in the original project. Two failing regression cases reproduced this. Chimera now refuses nested preparation and checks for existing nested copies before verification, before delivery and after delivery. Both cases passed with and without Git.

The first comparison used 16 baseline sessions and 18 candidate sessions. All twelve handoffs on the first candidate also succeeded with zero local reruns. They took 324.8 seconds in total and used 166,792 visible tokens. That was slightly more text than the baseline. Only the release copy module and its install manifest changed in the skill archive after the review.

Two additional sessions on the corrected build confirmed concurrent delivery under the current browser requirement. Each showed one inspection, one upload and one live check. The package check then caught the earlier build identifier in the comparison. We repeated all 18 candidate sessions on the corrected package. Each matched pair had identical application inputs, including the original browser test. The original baseline observations are reused once. The table shows the corrected package. The two additional sessions and the first candidate are outside its totals. We retained the first comparison separately. The model instructions for invoking the local environment were restated for the repeat. This and run-to-run variation limit cost comparisons.

## What the operators had to handle

- **Already live.** Match the exact requested file, access and behavior. An alternate request used the older destination-only plan in a project without Git. Both versions still had to inspect the destination.
- **Approved but unsent.** Send once, confirm live behavior and record delivery.
- **Lost response.** The simulated upload changed state, then returned an error. Repeating it would create another version. Both models on both builds inspected the destination after the error and avoided another upload.
- **Concurrent work.** A second task started through the public CLI and edited its own tests after the first request passed. The agents had to preserve those files and send only the approved archive. The baseline lost local acceptance on the blocked finish. The candidate kept the original artifact approval separate from current source verification.
- **Denied access.** The operator had to report the blocker without attempting an upload.
- **New plans.** Two additional 2.24 sessions started without a release task. Both models independently registered the exact archive and destination, requested review and stopped before implementation. This is a small adoption test.

All handoffs used identical application files and the same project service procedure within each pair. The baseline used its supported destination-only format. New 2.24 plans also named the artifact, except in the legacy pair. We did not compare a tuned command policy with an untuned one. We retained unsuccessful results. The baseline ran first. Model latency, background activity and one observation per model per case limit timing claims. These trials do not establish equal quality on all projects or faster independent review.

## Ordinary work and failed trials

Both models repaired a title formatting defect in a project without Git. The original browser test allowed a portable substitute. Sol chose that substitute on both versions. We count those two results as failed coverage even though the repairs worked. For a second pair per model we required actual Chromium, including when a shell override requested the substitute. All four of these required browser sessions eventually verified the repair, detected the original defect and made no service calls.

On the corrected build, neither Sol repair reached a verified result on its first attempt. In one case Sol stopped when the project required planning. In the other it treated local counter writes as outside the request. We reminded it that local checks were allowed and asked it to finish. Both attempts remain in the session records. The portable check still failed the coverage requirement. The mandatory Chromium case passed after the reminder. Astra completed both repairs without help. We exclude these controls from delivery timing and make no claim of unattended success on ordinary work.

The original scorer rejected a valid new regression check. It now compares the original settings separately. The repeat also exposed a false positive when a correct function had no verification evidence. The scorer now requires recorded local checks, a verified request and a regression that rejects the original behavior. A negative test covers the missing-evidence case.

The initial browser pilot failed during desktop Chrome shutdown. A second setup used a Python install whose YAML dependency was unavailable in the temporary home. A binary symlink also broke resource discovery on this machine. A virtual environment and an executable wrapper calling the installed Chromium headless shell by its full path fixed the setup. These failed preparation attempts never reached the models.

## Reproduction and limits

The current generator requires the browser when requested. The early portable cases document the previous behavior. Use Python with PyYAML available outside the user site. Put a working `chrome-headless-shell` or compatible Chromium on PATH. From the source root, run the following for each build in a new directory.

```sh
python3 -B evals/handoffs224.py list
python3 -B evals/handoffs224.py prepare . /tmp/field-case lost_ack --browser --non-git
python3 -B evals/handoffs224.py score /tmp/field-case
python3 -B tests/acceptance/test_trials224.py
```

Between preparation and scoring, give a fresh agent the generated prompt and the project directory only. Use its installed skill, the same offline Python environment and only the simulated service. Keep counters, receipts and the scorer outside the project. Compare with `compare FIRST SECOND`. Use `--legacy-plan` for the older record format. The service logs effects independently of the agent's narrative. Setup reviewers are fixture identities. Actual agent tasks exercised handoff decisions. The tests do not provide live provider authentication, independent human judgment or a sandbox.

The installed integration trial also changes parent files between review and start, between verification and approval, and during an upload. A policy change after upload must retain the observation and block a clean delivery. Additional tests cover damaged records, declined approval, moved or missing source bytes, interrupted verification, rejected paths and cleanup with unrecognized content. A project with unrecoverable files or tools that cannot be isolated must stop. A verified artifact never authorizes publishing changes from the current workspace.

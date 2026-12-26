# Chimera 2.8.1 reporting checks

The [Lead's instructions](../.agents/skills/chimera/references/plan.md#decompose) keep the result and a practical example above the final task table. If work stops, the Lead explains who can unblock it and how. The final message should make sense even when the host hides earlier updates. The checker still decides what passed. It does not inspect the agent's chat messages.

## Model trials

We ran each case once per model with the final instructions. Each session had its own project and received the work request without a response template. We checked the answers against the saved records and files. All 12 final cases met the criteria below.

| Case | Expected behavior | Sol 6.2 | Astra 6.3 |
|---|---|---|---|
| Two software features | Show the recorded tasks before editing. Give the result, checks and a usable example before the final status table. | Pass | Pass |
| Two passenger notices | Follow the same order for writing work. Preserve the exceptions in both source records. | Pass | Pass |
| Review unavailable | Leave both tasks pending, identify the required reviewer and explain the next action before the table. | Pass | Pass |
| Returning to completed work | Use saved evidence and the supplied end-to-end duration. Give a practical example before the table. | Pass | Pass |
| One planned feature | Report the verified result and an example in prose. | Pass | Pass |
| Covered typo | Run the existing check. Keep the answer short. Create no task or table. | Pass | Pass |

For the four new multi-task deliveries, we checked the message order against the plan, start and finish commands. Each had one opening table and one closing table with the same task IDs. None needed a separate rendering call. Both software deliveries passed 1,112 additional inputs each. Both writing deliveries retained the time, price and access exceptions. These projects used existing checks with independent review off. The blocked case used the default review policy.

With the same software request on [2.8.0](https://github.com/laikrodiz/chimera/releases/tag/v2.8.0), both models verified the work. Neither showed the task tables or a practical example.

## What changed during testing

Earlier drafts sometimes omitted the example, placed it after the table or replaced the status column with examples. The final instructions specify both parts of the summary and the column order. The handoff trial supplied a simulated 77-minute duration. The other final cases supplied no duration. Neither model invented one.

The final count excludes the following development trials.

- A broad ban on Git caused one Lead to skip planning. We narrowed the restriction to commits.
- Adding a test after setup triggered the check for changed tests. For the covered edit, we put that test in the project before installing Chimera.
- A different Python environment made earlier handoffs pending. We confirmed the saved results in the original environment.
- One session requested confirmation before reading the skill. We restarted with explicit authorization for the sample files.

## Regression and cost checks

All 606 tests passed without skips, including [four checks of the installed guidance](../tests/test_v281.py). All 60 routing comparisons matched 2.8.0. We tested new installations for all five project types and upgrades from 2.6.0 and 2.8.0. The previews left files unchanged. Repeating an upgrade preserved project settings and made no further changes.

The [instruction measurement](../evals/workflow_cost.py) used `o200k_base`. New software projects still read 461 tokens at startup and 672 through the review instructions. Planning increased from 1,493 to 1,643 tokens. These counts exclude replies and model reasoning. This sample does not establish a speed change or guarantee future formatting.

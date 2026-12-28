# <img src="docs/workflow/mark.svg" width="32" height="32" alt=""> Chimera

**AI agents build. Engineering principles guide. Evidence decides.**

Chimera is a lightweight product development framework for AI agents. It keeps your requirements, decisions and exceptions in the project, where the next agent can find them. A local Python engine checks the work against those records before it marks a request complete.

[Get started](#get-started) · [Workflow charts](#explore-the-workflow) · [Repeat work](#when-work-repeats) · [Check reuse](#when-checks-run-again) · [State machines](#state-machines-and-event-order) · [Release 2.17.0](https://github.com/laikrodiz/chimera/releases/tag/v2.17.0)

## How much work does a request need?

Describe the outcome and what must stay the same. Your main agent, the **Lead**, checks the project rules, existing tools and evidence. You can use the same instructions on a small project or a large one.

- **A question** gets an answer without changing files.
- **A check or a small reversible edit** can go straight to existing project checks when they cover the work. The Lead reports exactly what passed.
- **New behavior or a change to a shared rule** needs a plan. The Lead checks who depends on that rule, including older versions and saved data.
- **An approved delivery** can use the verified package when the files, destination, procedure and access rules still match. If delivery was interrupted, the Lead checks the receipt before trying again.

If a prerequisite is missing, the Lead tells you what blocks the next step. A familiar request can require new work when an input, a contract or a risk changes.

## How a planned change works

The Lead selects [engineering guidance](.agents/skills/chimera/references/principles.md) for each risk. Each outcome you can verify separately gets its own task and check. When a request has several tasks, a combined check also tests how the parts work together.

The Lead chooses [what to automate](#when-work-repeats) before splitting work between agents. By default, higher-risk changes and multi-task plans require two independent reviews. One **Verifier** checks the plan. A different Verifier tests the result.

The engine can [run independent checks together](#when-checks-run-again) and reuse results that still apply. It requires current evidence for every mapped requirement. The Lead and Verifiers judge whether the plan covers the full request. You decide when to release.

> **Would the test have caught the bug?** For a planned software repair, Chimera runs the same test on the fix and on a copy with the bug restored. If both pass, the repair stays unverified.

<picture>
  <source media="(max-width: 683px)" srcset="docs/workflow/overview-mobile.svg">
  <img src="docs/workflow/overview.svg" alt="The Lead finds the rules, selects routes and plans checks. Separate Verifiers review the plan and result when required. Rejected plans return to 04. At 07 the team uses shared tools to build the change. Failed checks or rejected results return to 07. At 10 the engine confirms current evidence. You authorize delivery separately.">
</picture>

## Explore the workflow

Open a pair of steps for its chart, decision rules and next actions.

<details>
<summary><strong>01–02 · When does a change need a plan?</strong></summary>

The Lead reads `PROJECT.md` and follows links in `knowledge/` to find the rules, decisions and exceptions that apply. When work changes direction, the Lead checks which tasks and evidence the change affects. An amendment preserves the original request and records what changed.

<picture>
  <source media="(max-width: 683px)" srcset="docs/workflow/01-request-mobile.svg">
  <img src="docs/workflow/01-request.svg" alt="Questions end with an answer. Covered edits report project checks only. Planned changes retrieve rules and decisions in full, identify the contracts to implement and check prerequisite tasks.">
</picture>

[Project records](.agents/skills/chimera/references/records.md) · [Decisions and documentation](.agents/skills/chimera/references/knowledge.md)

</details>

<details>
<summary><strong>03–04 · Which checks does each risk add?</strong></summary>

The Lead combines all applicable routes. A repair that touches private data must catch the original defect **and** show that private data stays out of relevant outputs and logs. The Lead maps every recorded requirement, including exclusions, to a check or an observation.

<picture>
  <source media="(max-width: 683px)" srcset="docs/workflow/02-routing-mobile.svg">
  <img src="docs/workflow/02-routing.svg" alt="The Lead combines the routes for the change. A repair requires regression evidence, privacy requires exclusion checks and performance requires a controlled comparison. All matching requirements apply.">
</picture>

[Routing and playbooks](.agents/skills/chimera/references/routing.md) · [State machines and event order](#state-machines-and-event-order)

</details>

<details>
<summary><strong>05–06 · Who checks the plan before work begins?</strong></summary>

The plan Verifier asks which wrong result could pass the proposed tests. If the plan needs work, it returns to step 04. Before edits begin, Chimera records the agreed requirements, checks and starting state of the files. In larger projects, tasks can [share a file inventory](docs/upgrade212.md#what-changes-on-disk) while keeping their own starting points.

<picture>
  <source media="(max-width: 683px)" srcset="docs/workflow/03-plan-mobile.svg">
  <img src="docs/workflow/03-plan.svg" alt="The review policy determines when a separate Verifier must approve the plan. Chimera records the starting state of each task. A changed requirement goes through an amendment.">
</picture>

[Review settings](.agents/skills/chimera/references/cli.md#review-selection) · [Changing requirements](docs/upgrade26.md)

</details>

<details>
<summary><strong>07–08 · When can Engineers work in parallel?</strong></summary>

The Lead can work alone or assign independent tasks to **Engineers**. Your AI tool launches them in separate workspaces. If the tasks need the same calculation, the Lead can give both Engineers one proven tool and separate output files.

As Engineers finish, the Lead can [collect one or several assignments](docs/upgrade213.md#collect-stopped-workers) in a single command. Chimera tests each change in a temporary copy and again in the main project. It stops at the first failure. If collection is interrupted, the Lead can [resume from the recorded state](docs/upgrade213.md#recover-after-interruption).

After verification, Chimera removes eligible copies and retries busy ones later. It [protects disputed files and externally created Git worktrees](docs/upgrade213.md#where-disk-space-goes).

Even with one Lead, the engine can run independent tests at the same time. Several checks and the Verifier can [inspect the same build](docs/upgrade211.md#share-a-build).

<picture>
  <source media="(max-width: 683px)" srcset="docs/workflow/04-build-mobile.svg">
  <img src="docs/workflow/04-build.svg" alt="Engineers can share a read-only tool and write to separate files. The Lead collects ready assignments together. Chimera tests each change in order and stops on failure. A repair must pass its test and fail for the expected reason when the defect is restored.">
</picture>

[Engineer assignments](docs/upgrade28.md) · [Regression tests](.agents/skills/chimera/references/cli.md#software-regression-checks) · [Sequence tests](#state-machines-and-event-order)

</details>

<details>
<summary><strong>09–10 · Why can passing tests leave a request open?</strong></summary>

A task can pass while the combined check or a required review is still pending. For software, the result Verifier writes an independent test for a risk the original checks may have missed. Approval applies only to the reviewed revision. A missing or changed task report can still block completion.

<picture>
  <source media="(max-width: 683px)" srcset="docs/workflow/05-review-mobile.svg">
  <img src="docs/workflow/05-review.svg" alt="At 09 a fresh Verifier challenges the result when required. At 10 the engine checks the plan, starting records and reports, reuses eligible results and runs the remaining checks. A failure returns the work to 07.">
</picture>

[Evidence and reviews](.agents/skills/chimera/references/cli.md#evidence-and-reviews) · [When checks run again](#when-checks-run-again) · [Why a check ran](docs/upgrade211.md#inspect-repeated-work)

</details>

<details>
<summary><strong>11–12 · Who decides when to release?</strong></summary>

**`REQUEST VERIFIED`** means the whole local plan met its requirements on that revision. You decide whether to commit, publish or deploy. The Lead records a known destination in the plan so reviewers can check it. Recording a destination grants no permission.

For an [already verified build](.agents/skills/chimera/references/deliver.md#release), the Lead confirms the package, destination and access rules and runs the final checks. If an earlier attempt may have succeeded, the Lead checks the receipt first. After delivery, the Lead verifies the live result and records the handoff.

<picture>
  <source media="(max-width: 683px)" srcset="docs/workflow/06-delivery-mobile.svg">
  <img src="docs/workflow/06-delivery.svg" alt="The engine records the result for the full plan. The owner authorizes delivery. Marking a prerequisite as delivered preserves evidence for other tasks in the same plan if only the status changes. Check the live result and record what you learned.">
</picture>

[Measuring outcomes](.agents/skills/chimera/references/operate.md#outcomes) · [Protected GitHub workflow](.agents/skills/chimera/references/guide.md)

</details>

## When work repeats

The first time you ask for a report, the agent might have to work out how to produce it. Next time, the project can already contain the command, the inputs it needs and instructions for handling a failure.

The Lead looks for a trusted tool before repeating a predictable step. If a batch or a second manual check makes automation worthwhile, the Lead verifies one example independently and scripts the repeatable part. A small one-off edit can stay simple.

<picture>
  <source media="(max-width: 683px)" srcset="docs/workflow/automation-mobile.svg">
  <img src="docs/workflow/automation.svg" alt="Reuse a suitable tool, write a small script if the effort pays off, or do the step directly. Validate new output before replacing existing work. Save recurring tools and their instructions in the project. People keep approval authority.">
</picture>

The agent makes this choice during planning. Chimera does not monitor your activity in the background. **Reusing a tool and trusting a past result are separate decisions.** The same command can run every week with new inputs. Each new report still needs its own evidence.

[Automation guidance](.agents/skills/chimera/references/build.md#automate) · [18 engineering principles](.agents/skills/chimera/references/principles.md) · [How repeated corrections become checks](.agents/skills/chimera/references/improve.md#enforce)

## When checks run again

The Lead considers two questions when it sets up local checks.

- **Can the checks run together?** They must be able to run without interfering with each other.
- **Can a previous result count again?** The check must give the same answer for the same inputs, and Chimera must be able to track those inputs.

Chimera uses those decisions to schedule the checks. You can ask for the work in ordinary language. You do not need to choose a test order or launch extra agents.

<details>
<summary><strong>08 · When can two checks run at the same time?</strong></summary>

In this example, both tasks are ready and their tests use separate resources. If either fails, the combined check waits for a fix. Each task keeps its own report.

<picture>
  <source media="(max-width: 683px)" srcset="docs/workflow/scheduling-mobile.svg">
  <img src="docs/workflow/scheduling.svg" alt="Two eligible task checks start together. If both pass, Chimera tests how the parts work together. If either fails, Chimera reports the failure and defers the combined check.">
</picture>

Across tasks, the engine requires stable inputs and both `parallel_safe: true` and `reusable: true`. Dependencies, shared resources or checks that need a specific order can keep the work sequential.

[How scheduling works](docs/upgrade212.md#which-checks-can-run-together) · [Timing and storage trials](docs/validation213.md) · [Upgrade notes for existing checks](docs/validation2121.md#before-upgrading)

</details>

<details>
<summary><strong>08–10 · Why one test runs once and another runs twice</strong></summary>

Both checks pass before review. The build stays the same, but the live service can change at any time.

<picture>
  <source media="(max-width: 683px)" srcset="docs/workflow/reuse-mobile.svg">
  <img src="docs/workflow/reuse.svg" alt="At step 08 a local test and a live service check pass. At 09 a Verifier tests a separate risk. At 10 Chimera reuses the local result because its inputs match and checks the live service again.">
</picture>

Built-in file checks can qualify for reuse automatically. For each command in a new local plan, the Lead must record a reuse decision. If a command reads a live service, depends on the clock or has uncertain inputs, the Lead sets `reusable: false`. Changed inputs, tools or tracked environment settings can invalidate a result. An independent test still runs separately when required.

By default, a reusable command depends on the whole visible project. If a local check can run entirely from a known set of files, the Lead can declare those files with `snapshot`. Chimera runs the check in a temporary copy. An edit outside that set can leave the test result valid. The changed document or code still needs its own checks and any required review.

[Configure reusable checks](.agents/skills/chimera/references/records.md#checks-in-chimerayml) · [How snapshots work](docs/validation216.md#what-changed)

</details>

## State machines and event order

If you close a search panel before the results arrive, a late reply must leave it closed. Checking only the final screen could miss the panel briefly reopening.

When a project records a sequence risk, each affected software task needs an automated test that checks what happens after each relevant event.

<details>
<summary><strong>03–08 · How a state rule becomes a test</strong></summary>

At 03, identify the risk. At 04, define the check. At 07, choose the simplest state model. At 08, test both event orders. A **guard** decides which transitions are allowed. An **invariant** must hold after every event.

<picture>
  <source media="(max-width: 683px)" srcset="docs/workflow/state-machines-mobile.svg">
  <img src="docs/workflow/state-machines.svg" alt="A reply may update the open panel only if it matches the active request. Closing the panel first makes a late reply ineffective. The test checks the state and side effects after each event.">
</picture>

[State design](.agents/skills/chimera/references/design.md#state) · [How to require sequence checks](docs/upgrade23.md)

</details>

## What you see in chat

The Lead shows task IDs, progress and blockers. On repeat verification, Chimera groups unchanged results on one line and lists the path to each task’s evidence. New failures and warnings stay visible.

The final reply explains what passed, what remains untested and how to try the result. For several tasks, it ends with a status table.

A new agent in the same workspace can resume from the plans and evidence in `.chimera/local/`. If a step takes longer than expected, the Lead checks what is still running and whether the work has changed. You do not need to set a time budget.

### How to read a long check

After 30 seconds, a running local check can show the time of a previous pass alongside the elapsed time and the configured timeout. Chimera shows that comparison only when it has a suitable measurement from matching inputs and a matching recorded environment.

<picture>
  <source media="(max-width: 683px)" srcset="docs/workflow/timing-mobile.svg">
  <img src="docs/workflow/timing.svg" alt="Example of a check still running after 30 seconds. A previous run passed in 72 seconds. Only the configured 120-second timeout limits this attempt. The earlier time cannot predict or approve the result.">
</picture>

The earlier time helps you judge progress. It cannot stop a check or make it pass. If the Lead cannot make a useful comparison, it explains what remains uncertain.

## Get started

You need Python 3.10 or later and an agent that can read files and run commands. Independent reviews need separate agent sessions.

1. [Install Chimera](docs/getting-started.md#install-chimera) and open a new agent session.
2. [Set up a new project](docs/getting-started.md#add-chimera-to-a-project), [migrate existing work](#bring-an-existing-project-into-chimera) or [upgrade Chimera](docs/getting-started.md#upgrade-an-existing-project).
3. [Connect your checks](docs/getting-started.md#connect-your-checks) in `chimera.yml`. Describe the result you want and what must stay the same.

### Bring an existing project into Chimera

After the full installation, enter `/chimera-migrate` to [preview the changes](docs/upgrade29.md). Review the files, rules, tasks and checks before replying **Yes** or **No** in the same chat.

**Run only trusted code.** Local checks have your file and network permissions.

[Project types](.agents/skills/chimera/references/kinds.md) · [Command reference](.agents/skills/chimera/references/cli.md) · [Validation report and limits](docs/validation217.md) · [Release preparation](docs/release.md)

---

*Agents are replaceable. Knowledge, decisions, engineering obligations and evidence of correctness should outlive them.*

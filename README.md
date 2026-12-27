# <img src="docs/workflow/mark.svg" width="32" height="32" alt=""> Chimera

**AI agents build. Engineering principles guide. Evidence decides.**

Chimera is a lightweight product development framework for AI agents. It keeps your requirements, decisions and exceptions in the project so a new agent can pick up where the last one stopped. A local Python engine checks each outcome and the work as a whole.

[Get started](#get-started) · [Workflow charts](#explore-the-workflow) · [Parallel checks and reuse](#when-checks-run-again) · [State machines](#state-machines-and-event-order) · [Release 2.12.0](https://github.com/laikrodiz/chimera/releases/tag/v2.12.0)

> **Would the test have caught the bug?** For a planned software repair, Chimera runs the same test on the fix and on a copy with the bug restored. If both pass, the repair stays unverified.

## How a planned change works

Your main agent, the **Lead**, finds the rules that apply and selects the relevant [engineering guidance](.agents/skills/chimera/references/principles.md). Each outcome you can verify separately gets its own task and check. For several tasks, a combined check tests how the parts work together.

By default, higher-risk changes and multi-task plans require two independent reviews. One **Verifier** checks the plan. A different Verifier tests the result. The engine can [run independent checks together](#when-checks-run-again) and reuse results that still apply. It confirms the request only when every requirement has current evidence.

<picture>
  <source media="(max-width: 683px)" srcset="docs/workflow/overview-mobile.svg">
  <img src="docs/workflow/overview.svg" alt="The Lead finds the rules, selects routes and plans checks. If required, separate Verifiers review the plan and the result. Rejected plans return to step 04. Failed checks and rejected results return to 07. At 10 the engine confirms current evidence for every task. You authorize delivery separately.">
</picture>

## Explore the workflow

Open a pair of steps for its chart, decision rules and next actions.

<details>
<summary><strong>01–02 · When does a change need a plan?</strong></summary>

A question leaves files untouched. A small, reversible edit can use existing checks if they cover it. For new behavior, the Lead reads `PROJECT.md` and follows links in `knowledge/` to find the rules, decisions and exceptions that apply.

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

The Lead can work alone or assign independent tasks to **Engineers**. Your AI tool launches them in separate workspaces. Chimera tests each Engineer’s change in a temporary copy and again in the main project. Where the file system supports it, these copies share disk space until a file changes.

Even with one Lead, the engine can run independent tests at the same time. Several checks and the Verifier can [inspect the same build](docs/upgrade211.md#share-a-build).

<picture>
  <source media="(max-width: 683px)" srcset="docs/workflow/04-build-mobile.svg">
  <img src="docs/workflow/04-build.svg" alt="Engineers work in separate copies. The Lead collects their changes one at a time. The engine can run independent checks together. A repair must pass its test and fail for the expected reason when the defect is restored.">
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

**`REQUEST VERIFIED`** means the whole local plan met its requirements on that revision. You decide whether to commit, publish or deploy. For an [already verified build](docs/upgrade211.md#deliver-already-verified-work), confirm the exact package, destination and access rules. After delivery, check the live result and compare it with your goal.

<picture>
  <source media="(max-width: 683px)" srcset="docs/workflow/06-delivery-mobile.svg">
  <img src="docs/workflow/06-delivery.svg" alt="The engine records the result for the full plan. The owner authorizes delivery. Marking a prerequisite as delivered preserves evidence for other tasks in the same plan if only the status changes. Check the live result and record what you learned.">
</picture>

[Measuring outcomes](.agents/skills/chimera/references/operate.md#outcomes) · [Protected GitHub workflow](.agents/skills/chimera/references/guide.md)

</details>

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

[How scheduling works](docs/upgrade212.md#which-checks-can-run-together) · [Timing and storage trials](docs/validation212.md#repeat-verification)

</details>

<details>
<summary><strong>08–10 · Why one test runs once and another runs twice</strong></summary>

Both checks pass before review. The build stays the same, but the live service can change at any time.

<picture>
  <source media="(max-width: 683px)" srcset="docs/workflow/reuse-mobile.svg">
  <img src="docs/workflow/reuse.svg" alt="At step 08 a local test and a live service check pass. At 09 a Verifier tests a separate risk. At 10 Chimera reuses the local result because its inputs match and checks the live service again.">
</picture>

Built-in file checks can qualify for reuse automatically. For each command in a new local plan, the Lead must record a reuse decision. If a command reads a live service, depends on the clock or has uncertain inputs, the Lead sets `reusable: false`. An independent test still runs separately when required.

[Configure reusable checks](docs/upgrade211.md#choose-a-command) · [Verification trials and limits](docs/validation211.md)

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

A new agent in the same workspace can resume from the plans and evidence in `.chimera/local/`.

## Get started

You need Python 3.10 or later and an agent that can read files and run commands. Independent reviews need separate agent sessions.

1. [Install Chimera](docs/getting-started.md#install-chimera) and open a new agent session.
2. [Set up a new project](docs/getting-started.md#add-chimera-to-a-project), [migrate existing work](#bring-an-existing-project-into-chimera) or [upgrade Chimera](docs/getting-started.md#upgrade-an-existing-project).
3. [Connect your checks](docs/getting-started.md#connect-your-checks) in `chimera.yml`. Describe the result you want and what must stay the same.

### Bring an existing project into Chimera

After the full installation, enter `/chimera-migrate` to [preview the changes](docs/upgrade29.md). Review the files, rules, tasks and checks before replying **Yes** or **No** in the same chat.

**Run only trusted code.** Local checks have your file and network permissions.

[Project types](.agents/skills/chimera/references/kinds.md) · [Command reference](.agents/skills/chimera/references/cli.md) · [Validation report](docs/validation212.md)

---

*Agents are replaceable. Knowledge, decisions, engineering obligations and evidence of correctness should outlive them.*

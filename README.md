# <img src="docs/workflow/mark.svg" width="32" height="32" alt=""> Chimera

**A product development framework for AI agents.**

Tell your agent what people should be able to do and what must stay the same. Chimera helps it turn that request into a decision, a preview or a working change. It keeps the rules in your project so another agent can pick up where you left off.

[Get started](#get-started) · [The five skills](docs/product-skills.md) · [How it works](#how-a-planned-change-works) · [Deliver a change](#deliver-an-approved-version) · [Download 2.24.0](https://github.com/laikrodiz/chimera/releases/download/v2.24.0/chimera-2.24.0.zip) · [Release notes](https://github.com/laikrodiz/chimera/releases/tag/v2.24.0)

## What do you need?

Start with `$chimera` and use your own words. Your agent selects the relevant skill. You can also name one directly or combine several in a single request.

<picture>
  <source media="(max-width: 683px)" srcset="docs/workflow/outcomes-mobile.svg">
  <img src="docs/workflow/outcomes.svg" alt="Five ways to use Chimera. Advise compares options and recommends one. Preview shows a sample. Make changes the product and tests the result. Check reports findings without edits. Measure compares the observed outcome with the goal. These are choices, not required steps.">
</picture>

> **Try it**
>
> $chimera Show me two ways customers could change a booking. Keep existing reservations valid. Recommend one and wait before editing.

You get two different experiences to compare and a reason to choose one. If you have already settled on a design, ask for a single faithful preview. When you want it built, point to the version you chose and describe any changes.

[Advise](docs/product-skills.md#advise) · [Preview](docs/product-skills.md#preview) · [Make](docs/product-skills.md#make) · [Check](docs/product-skills.md#check) · [Measure](docs/product-skills.md#measure)

### How much work does a request need?

- **Advice, previews and assessments** leave the product untouched. You can use them on a document, design or service before setting up a project.
- **A small, reversible correction** can go straight to existing checks when they cover it. The agent reports what those checks established.
- **A change in behavior** needs a plan. Chimera links each requirement to evidence, checks how the pieces work together and records what remains open.
- **An approved version** can go straight to [delivery](#deliver-an-approved-version) with your permission. The agent checks what is already live before it sends anything.

## How a planned change works

Your main agent is the **Lead**. It starts with a question that can change the design. **Where could this look right and still fail the person using it?**

A customer might see a new pickup location while staff still receive the old one. The Lead follows the change from the screen to the instructions staff actually use. That determines which parts need work and which tests would expose a failure.

<picture>
  <source media="(max-width: 683px)" srcset="docs/workflow/overview-mobile.svg">
  <img src="docs/workflow/overview.svg" alt="Planned changes start with the owner's outcome and the project's rules. The Lead selects engineering methods, divides the work and plans checks. Where required, separate Verifiers review the plan and the result. A failed check sends the work back. The Python engine confirms current evidence before the owner can authorize delivery.">
</picture>

**The agent makes engineering decisions.** It selects [engineering methods](.agents/skills/chimera/references/principles.md) for the risks it finds. A privacy-sensitive repair needs evidence that the defect is gone and that private information stays out of outputs and logs.

**The Python engine checks the evidence.** It compares the work with the recorded plan, runs the project checks and requires current reviews. For a planned software repair, it runs the regression test on the fix and on a copy with the defect restored. If both pass, the repair stays open.

**You decide what success means.** A verified change can still miss a business goal. Measure helps you compare what happened with what you expected and identify other possible explanations.

## Explore the workflow

Open any pair of steps from the diagram. Each chart shows the decisions, the evidence and where the work goes next.

<details>
<summary><strong>01–02 · Which rules and decisions apply?</strong></summary>

The Lead reads the project brief and the relevant records in full, including exceptions, earlier decisions and their sources. It follows links to other features and checks who depends on the change. It opens additional manuals when it needs them.

<picture>
  <source media="(max-width: 683px)" srcset="docs/workflow/01-request-mobile.svg">
  <img src="docs/workflow/01-request.svg" alt="The intended outcome determines the work. Read-only requests stop with an answer. Covered corrections use existing checks. Planned changes retrieve governing records, dependencies and unresolved decisions. Migration has its own preview and consent.">
</picture>

[Project records](.agents/skills/chimera/references/records.md) · [Decisions and documentation](.agents/skills/chimera/references/knowledge.md)

</details>

<details>
<summary><strong>03–04 · How does the agent choose what to test?</strong></summary>

A route is a set of engineering methods and checks for a particular kind of work. All applicable routes combine. The Lead gives each independently testable outcome a task. If there are several tasks, the plan also needs a check of the combined result.

<picture>
  <source media="(max-width: 683px)" srcset="docs/workflow/02-routing-mobile.svg">
  <img src="docs/workflow/02-routing.svg" alt="A repair needs a regression test, privacy needs exclusion checks and performance needs a controlled comparison. When several risks apply, the plan must cover all of them.">
</picture>

[Routing and playbooks](.agents/skills/chimera/references/routing.md) · [State machines and event order](#state-machines-and-event-order)

</details>

<details>
<summary><strong>05–06 · When does a second agent review the plan?</strong></summary>

By default, product plans, multiple tasks and higher-risk changes require independent review. A fresh agent, the **Verifier**, looks for a wrong result that could still pass the proposed tests. It reports material gaps together. Once the plan is ready, Chimera saves the requirements, checks and starting files.

If a requirement changes, the Lead assesses the impact and records the amendment. Work that depends on the old requirement pauses. Unrelated work can continue.

<picture>
  <source media="(max-width: 683px)" srcset="docs/workflow/03-plan-mobile.svg">
  <img src="docs/workflow/03-plan.svg" alt="The project policy determines whether independent reviews apply. The plan Verifier checks the proposed evidence. Chimera then records the starting state. A change to the agreement requires an impact assessment.">
</picture>

[Review settings](.agents/skills/chimera/references/cli.md#review-selection) · [Review a correction](docs/upgrade218.md#review-a-correction) · [Changing requirements](docs/upgrade26.md)

</details>

<details>
<summary><strong>07–08 · What can run in parallel?</strong></summary>

The Lead can work alone or assign independent tasks to **Engineers**. Your AI tool launches them in separate workspaces. Each gets the relevant records, its own files and a way to test its work. A task that needs another task's output waits for it.

The Lead can [collect completed work](docs/upgrade213.md#collect-stopped-workers) in a batch. Chimera tests each change in a temporary copy and again in the main project. A failure stops collection. After verification, Chimera [cleans up eligible copies](docs/upgrade213.md#where-disk-space-goes) and protects disputed edits.

<picture>
  <source media="(max-width: 683px)" srcset="docs/workflow/04-build-mobile.svg">
  <img src="docs/workflow/04-build.svg" alt="Engineers work in separate copies and share proven tools. The Lead integrates their work and checks the combined product. A repair test must pass on the fix and catch the restored defect.">
</picture>

[Engineer assignments](docs/upgrade28.md) · [Regression tests](.agents/skills/chimera/references/cli.md#software-regression-checks) · [Parallel checks](#when-checks-run-again)

</details>

<details>
<summary><strong>09–10 · Why can passing tests leave a request open?</strong></summary>

A required review, a missing record or an untested interaction can still block completion. When review is required, a different Verifier examines the actual result. For software, that agent writes an independent test. Approval applies only to the reviewed revision.

<picture>
  <source media="(max-width: 683px)" srcset="docs/workflow/05-review-mobile.svg">
  <img src="docs/workflow/05-review.svg" alt="An independent Verifier challenges the result when required. The engine checks each task, the combined result, review decisions and the evidence. A failed check sends the work back for repair.">
</picture>

[Evidence and reviews](.agents/skills/chimera/references/cli.md#evidence-and-reviews) · [When to stop](docs/upgrade218.md#when-to-stop)

</details>

<details>
<summary><strong>11–12 · Who decides when to release?</strong></summary>

**`REQUEST VERIFIED`** means the recorded plan passed for that revision. You decide whether to release it. If you give permission, the Lead confirms that the approved version is still eligible and checks the destination. After delivery, the Lead confirms what users can access and do.

<picture>
  <source media="(max-width: 683px)" srcset="docs/workflow/06-delivery-mobile.svg">
  <img src="docs/workflow/06-delivery.svg" alt="Verification and delivery are separate decisions. The owner authorizes the release. The Lead checks what is live, sends the approved version only if needed and confirms the result. The team can then measure the effect on users.">
</picture>

[Delivery and recovery](.agents/skills/chimera/references/deliver.md#release) · [Measuring outcomes](.agents/skills/chimera/references/operate.md#outcomes) · [Protected GitHub workflow](.agents/skills/chimera/references/guide.md)

</details>

## Deliver an approved version

Suppose you approved a preview yesterday. Today someone is working on a different change. You can ask **“Publish the version I approved yesterday. Leave today’s work out.”**

When the plan identifies the exact package and destination, Chimera checks that the file still matches the reviewed version and that the approval still applies. The agent can then check the destination without rebuilding the product or repeating the local test suite.

- **Already live.** The agent checks access and behavior, then confirms delivery without another upload.
- **Ready to send.** With your permission, the agent sends the approved file once and checks what users receive. If the upload response is lost, it checks the destination before deciding what to do next.
- **Other work in progress.** The agent can use the approved package if Chimera can still prove its identity. If the original files are needed, the agent can prepare a temporary copy and verify the release there. Missing evidence or a change to the rules can stop delivery.

This check covers the approved version. If you want the latest edits included, they need their own evidence. The destination must supply trustworthy information about the live version.

[Delivery guide](docs/upgrade224.md) · [How we tested interrupted and concurrent deliveries](docs/validation224.md)

## When work repeats

A reliable way to test an important customer journey belongs in the project. The next agent can use it without reconstructing the previous conversation. When you authorize changes, the Lead can improve an existing test, automate a worthwhile repeat or document a manual procedure.

**Knowing how to run a check and knowing its result is still valid are separate questions.** The same tool can produce a new report every week. Each report needs its own evidence.

<details>
<summary><strong>When is a script worth writing?</strong></summary>

<picture>
  <source media="(max-width: 683px)" srcset="docs/workflow/automation-mobile.svg">
  <img src="docs/workflow/automation.svg" alt="Reuse a proven tool when possible. Automate predictable work when the effort pays off. Validate output before replacing existing work and document recurring procedures.">
</picture>

[Automation guidance](.agents/skills/chimera/references/build.md#automate) · [How repeated corrections become checks](.agents/skills/chimera/references/improve.md#enforce)

</details>

## When checks run again

Chimera can reuse a repeatable result when the inputs, check and relevant environment still match. If an outside service can change independently, a previous observation cannot establish its current state.

<picture>
  <source media="(max-width: 683px)" srcset="docs/workflow/reuse-mobile.svg">
  <img src="docs/workflow/reuse.svg" alt="A calculation on a complete, unchanged set of files can keep its passing result through review. A service can change independently, so the final check must observe it again. A new failure blocks completion.">
</picture>

<details>
<summary><strong>How does Chimera decide what to reuse?</strong></summary>

A command needs a deliberate reuse setting. By default, a reusable command depends on the visible project. A self-contained test can declare a smaller set of files with `snapshot`. A change outside that set can leave the result valid. The changed work still needs its own checks and any required review.

If a review is pending and the evidence is unchanged, repeating the command can return the pending decision without relaunching the checks. If verification stops halfway, Chimera suspends the old completion record. The team must resolve the unfinished checks before delivery.

[Configure checks](.agents/skills/chimera/references/records.md#checks-in-chimerayml) · [Snapshot limits](docs/upgrade219.md#before-upgrading-a-project-with-snapshot-checks) · [Interrupted verification](docs/upgrade220.md#recover-an-interrupted-verification)

</details>

<details>
<summary><strong>When can two checks run at the same time?</strong></summary>

Independent checks can run together even with one Lead. Across tasks, local checks require stable inputs and both `parallel_safe: true` and `reusable: true`. Dependencies and shared resources can require a specific order.

<picture>
  <source media="(max-width: 683px)" srcset="docs/workflow/scheduling-mobile.svg">
  <img src="docs/workflow/scheduling.svg" alt="Two independent tasks run their checks at the same time. If both pass, Chimera checks the combined result. A failure defers the combined check.">
</picture>

[How scheduling works](docs/upgrade212.md#which-checks-can-run-together) · [Test input selection](docs/upgrade219.md#designing-a-check)

</details>

## State machines and event order

If a customer closes a search panel before the results arrive, a late reply must leave it closed. A final screenshot can miss the panel briefly reopening.

When order matters, the Lead identifies who controls the state, which changes are allowed and what must stay true after each event. A recorded sequence risk requires an automated sequence test for each affected software task.

<details>
<summary><strong>How does a state rule become a test?</strong></summary>

<picture>
  <source media="(max-width: 683px)" srcset="docs/workflow/state-machines-mobile.svg">
  <img src="docs/workflow/state-machines.svg" alt="Test both orders of closing a panel and receiving a reply. Check the visible state, stored state and side effects after each event.">
</picture>

[State design](.agents/skills/chimera/references/design.md#state) · [How to require sequence checks](docs/upgrade23.md)

</details>

## What you see in chat

The Lead reports progress, blockers and what to try. For several tasks, it includes task IDs and a status table. A new agent can [resume in the same workspace](docs/upgrade221.md#resume-local-work) from the request, decisions and local evidence.

### How to read a long check

After 30 seconds, Chimera can show an earlier pass time from comparable inputs and environment. The earlier time gives context. Only the configured timeout limits the current attempt.

<details>
<summary><strong>See an example and find out why a check ran again</strong></summary>

<picture>
  <source media="(max-width: 683px)" srcset="docs/workflow/timing-mobile.svg">
  <img src="docs/workflow/timing.svg" alt="A check has run for 30 seconds. An earlier pass took 72 seconds. The configured timeout is 120 seconds. Check history can explain repeated work but cannot predict completion.">
</picture>

[Inspect execution history](docs/upgrade218.md#inspect-costs) · [Read the review summary](docs/upgrade219.md#reading-the-review-packet)

</details>

## Get started

You need Python 3.10 or later and an agent that can read project files and run commands. Independent reviews require separate agent sessions.

1. [Install the full package](docs/getting-started.md#install-chimera) and open a new session. The [single skill ZIP](https://github.com/laikrodiz/chimera/releases/download/v2.24.0/chimera-2.24.0-skill.zip) also supports all five outcomes by name.
2. Ask for advice or a preview right away. For ongoing work, [set up a project](docs/getting-started.md#add-chimera-to-a-project) and [connect its checks](docs/getting-started.md#connect-your-checks).
3. Describe what should change, who it affects and what must stay the same.

### Bring an existing project into Chimera

With the full installation, start `/chimera-migrate` yourself. Review the [proposed changes](docs/upgrade29.md) and approve or decline them in the same chat. A changed proposal needs new approval.

### Upgrade an existing project

If you already use Chimera, [preview the upgrade](docs/getting-started.md#upgrade-an-existing-project). Existing update preferences and project pins still apply. If you use isolated checks, [review their inputs](docs/upgrade219.md#before-upgrading-a-project-with-snapshot-checks).

**Use trusted code.** Local commands have your file and network access. The engine enforces recorded requirements. People and agents still judge whether those requirements cover the real need and whether the tests are meaningful.

[Project types](.agents/skills/chimera/references/kinds.md) · [Command reference](.agents/skills/chimera/references/cli.md) · [Validation and limits](docs/validation224.md) · [Release procedure](docs/release.md) · [Checksums](https://github.com/laikrodiz/chimera/releases/download/v2.24.0/SHA256SUMS)

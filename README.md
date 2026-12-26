# Chimera

**Chimera gives AI agents a shared record of what to build and how to check it.**

Most products last longer than one conversation. Chimera keeps your decisions, plans, and test results in your project. When you switch agents, the next one can see which rules still apply and where to resume.

[Get started](docs/getting-started.md) · [Download 2.8.1](https://github.com/laikrodiz/chimera/releases/download/v2.8.1/chimera-2.8.1.zip) · [Upgrade](docs/getting-started.md#upgrade-an-existing-project) · [Release notes](https://github.com/laikrodiz/chimera/releases/tag/v2.8.1)

**New in 2.8.1** · [See what changed and what to try](#what-you-see-in-chat) without scrolling through the work history. The final reply puts the result and a practical example above the updated task table.

## How a planned change works

You set the goal. The **Lead** is your main AI agent. Chimera’s **skill** tells it how to plan and build the change. The **Local Checker** runs tests on your computer and saves the results. When required, a separate agent called a **Verifier** reviews the plan or result.

<picture>
  <source media="(max-width: 600px)" srcset="docs/main-flow-mobile.svg">
  <img src="docs/main-flow.svg" alt="You set a goal. The Lead plans the work and its checks. The Local Checker records the starting point before edits. The Lead builds and updates the records. The checker runs tests and records the required reviews. The Lead reports the result and what to try. You decide when to release.">
</picture>

**Why lock the plan?** Chimera saves the agreed checks and original files for comparison. You can still edit the files. If a required check disappears, the request stays open. Passing one task does not verify the full request.

<details>
<summary>What carries over to the next chat?</summary>

The Lead updates the project documentation as the product changes. It keeps business rules, exceptions, and the reasons for decisions in plain text. You can read and share these **project records** in `PROJECT.md` and `knowledge/`.

Detailed plans, original file copies, and test reports stay on your computer in `.chimera/local/`. This **local evidence** lets a new agent in the same folder see what passed, what changed, and where to resume. A fresh copy from Git needs its own checks.

</details>

## What you see in chat

For one task, the Lead uses a short message. For several tasks, you see a table before edits begin. Each row has a task ID, an outcome and a status. The Lead gives short updates as work progresses and flags blockers immediately. You can ask for the full table at any time.

<picture>
  <source media="(max-width: 600px)" srcset="docs/task-updates-mobile.svg">
  <img src="docs/task-updates.svg" alt="Example with two tasks. TASK-014 adds name search and TASK-015 adds a status filter. The Lead reports progress in one line. The final reply explains what passed and how to try both changes together, then shows both task IDs with their latest status.">
</picture>

The **Result** explains what changed, which checks passed and what remains untested. The Lead includes elapsed time only when it has a measurement for the whole request. **Try** gives you a safe example and the expected result. If work stops, **Next** explains who can unblock it and how.

## How the workflow adapts

The Lead chooses a path based on size and risk. Existing checks may be enough for a small edit. Several outcomes need separate tasks. Even one task can require review if it affects privacy or security.

<picture>
  <source media="(max-width: 600px)" srcset="docs/request-paths-mobile.svg">
  <img src="docs/request-paths.svg" alt="A question leaves files untouched. A small edit covered by existing checks skips a full plan. A planned change includes checks for each requirement. Multiple outcomes get separate tasks and a combined check. Multiple tasks or higher risks trigger independent reviews by default.">
</picture>

<details>
<summary>When do Engineers and Verifiers get involved?</summary>

The Lead gives each outcome a task and a check, even when it does all the work itself. For independent tasks, the Lead can choose helper agents called **Engineers**.

Chimera checks that the selected tasks are ready, then [prepares the assignments together](docs/upgrade28.md#prepare-a-set-of-engineers). Each Engineer gets a separate project copy and instructions. Your AI tool starts the agents. The Lead brings their changes back one at a time. Chimera checks each change before and after it enters the project, then checks that the parts work together.

Independent tests can run in parallel even with one agent. Only mark tests as [safe to run together](docs/upgrade28.md#collect-completed-work) if they can run without interfering with each other.

By default, Chimera requires two independent reviews for requests with several tasks or higher risks. One **Verifier** checks the plan before editing. A different Verifier uses the requirements to identify possible failures, then tests the finished work independently. After approval, Chimera checks the final files again.

Each Verifier needs a fresh session. If a required reviewer is unavailable, the request stays open. You can [change the review settings](.agents/skills/chimera/references/cli.md#review-selection) or request review for one plan.

</details>

## What if I change a requirement?

Tell the Lead what changed. Before editing, Chimera uses shared files, rules, and tests to show which tasks need attention. The Lead also looks for connections missing from the project records.

<picture>
  <source media="(max-width: 600px)" srcset="docs/mid-work-change-mobile.svg">
  <img src="docs/mid-work-change.svg" alt="Before applying a correction, preview which tasks to revise, recheck, keep, or add. Independent tasks can continue. The whole revised request still needs a combined check and any required reviews.">
</picture>

The Lead pauses affected work. Existing tasks keep their files and history. Earlier approvals cover only the original request. Chimera checks the revised result as a whole. [How to revise a request](docs/upgrade26.md)

## What can keep a request open?

Every line of the recorded request needs a test or a recorded observation. This includes instructions about what must stay unchanged. A rule linked to a file or action can require an extra check even when you never mention it again.

<picture>
  <source media="(max-width: 600px)" srcset="docs/verification-checks-mobile.svg">
  <img src="docs/verification-checks.svg" alt="A missing check for a matching rule can block a plan. A repair test must pass on the fix and catch the original problem. Built-in checks can verify a document’s structure. A person or a reviewer must judge its quality.">
</picture>

**Verified** means the recorded requirements passed their checks and any required reviews. If a check fails, the Lead fixes the problem and runs the checks again. Look for `REQUEST VERIFIED` for the whole plan. You decide when to release.

<details>
<summary>How does Chimera check a repair or a document?</summary>

For a planned software repair, the checker runs the test on the fixed code. It restores the original code in a temporary copy and runs the same test. That test must catch the original bug. If it passes both times, the fix stays unverified.

For documents, processes, and research, built-in checks can verify required sections, phrases, links, or table columns. A phrase can appear in a sentence that reverses its meaning. A reviewer checks the meaning, including limits and exceptions. For a real-world trial, the Lead records who checked the work and what they observed.

</details>

## Get started

You need Python 3.10 or later and an agent that can read files and run commands. [Install Chimera](docs/getting-started.md#install-chimera) or [upgrade an existing project](docs/getting-started.md#upgrade-an-existing-project). Ask your agent to record your rules and connect your tests.

**Run only trusted code.** Local checks use your file and network permissions.

[Project types](.agents/skills/chimera/references/kinds.md) · [Changing requirements](docs/upgrade26.md) · [Review settings](.agents/skills/chimera/references/cli.md#review-selection) · [GitHub](.agents/skills/chimera/references/guide.md) · [Command reference](.agents/skills/chimera/references/cli.md) · [Reporting tests](docs/validation281.md) · [Performance tests](docs/validation28.md)

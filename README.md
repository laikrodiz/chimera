# Chimera

**Chimera keeps your project decisions in one place and checks an AI agent’s work against them.**

Describe the result you want and what must stay the same. Your agent turns those requirements into tasks and checks. Chimera saves the rules, exceptions and reasons for decisions in your project. When you switch agents or start a new chat, the next agent can see what still applies and where to resume.

[Get started](#get-started) · [Download 2.9.1](https://github.com/laikrodiz/chimera/releases/download/v2.9.1/chimera-2.9.1.zip) · [Installation guide](docs/getting-started.md) · [Release notes](https://github.com/laikrodiz/chimera/releases/tag/v2.9.1)

**New in 2.9.1** · [Review a migration in chat](#bring-an-existing-project-into-chimera). The agent shows the proposed changes and waits for your reply. Rollback works the same way.

## How a planned change works

Chimera has two parts. A **skill** guides your main agent, the **Lead**, through planning and implementation. A **local checker** runs your tests and saves the results on your computer. When the work needs an independent review, a separate agent acts as the **Verifier**.

<picture>
  <source media="(max-width: 600px)" srcset="docs/main-flow-mobile.svg">
  <img src="docs/main-flow.svg" alt="You set the goal. The Lead plans a check for each requirement. Chimera saves the plan and original files, then checks the combined result. Failed checks send the work back for repair. Required reviews must pass. The Lead reports the result and you decide when to release.">
</picture>

**Why save the plan before editing?** It gives the checker a fixed point of comparison. If a required check disappears, the request stays open. Even if every task passes on its own, the combined result still has to work.

<details>
<summary>What carries over to the next chat?</summary>

The Lead updates the project documentation as the product changes. It keeps business rules, exceptions, and the reasons for decisions in plain text. You can read and share these **project records** in `PROJECT.md` and `knowledge/`.

Detailed plans, original file copies, and test reports stay on your computer in `.chimera/local/`. This **local evidence** lets a new agent in the same folder see what passed, what changed, and where to resume. A fresh copy from Git needs its own checks.

</details>

## Bring an existing project into Chimera

If you already have code, documentation or unfinished tasks, [install the full package](docs/getting-started.md#install-chimera). Start a new chat in the project and enter **`/chimera-migrate`** yourself. The agent can work from a process such as Lean-SDLC, your own instructions or a project with no formal workflow.

The agent asks you to resolve gaps and conflicting rules. It then shows which files will change, which requirements will carry over and which checks will run. Your project stays unchanged while you review the report.

<picture>
  <source media="(max-width: 600px)" srcset="docs/migration-mobile.svg">
  <img src="docs/migration.svg" alt="The preview leaves project files untouched. Code, tests and useful documents stay in place. Current rules become project records. Open tasks become proposals. The original workflow goes into a private archive. Reply Yes in chat to proceed or No to cancel.">
</picture>

**Reply Yes or No in the same chat.** Each preview works once. If you ask for a change, the agent revises the proposal and asks again. You never need to copy a preview ID.

To undo the migration before starting new work, enter `/chimera-migrate rollback`. Chimera shows what it would restore and waits for a new reply. It stops if restoring a file would overwrite a later edit. [Migration and recovery guide](docs/upgrade29.md)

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

You need Python 3.10 or later and an agent that can read files and run commands.

| Your project | Where to start |
|---|---|
| Starting from scratch | [Install Chimera](docs/getting-started.md#install-chimera), describe your product and [connect your checks](docs/getting-started.md#connect-your-checks). |
| Existing work without Chimera | [Preview a migration](docs/upgrade29.md#start-the-preview) with the separate migration skill. |
| Already using Chimera | [Upgrade the checker](docs/getting-started.md#upgrade-an-existing-project). Keep your existing records and settings. |

New shared installations enable [automatic updates](docs/upgrade22.md#choose-an-update-policy) for compatible releases. Chimera respects saved preferences and pinned projects. Updates never start a migration.

**Run only trusted code.** Local checks use your file and network permissions.

[Project types](.agents/skills/chimera/references/kinds.md) · [Changing requirements](docs/upgrade26.md) · [Review settings](.agents/skills/chimera/references/cli.md#review-selection) · [GitHub](.agents/skills/chimera/references/guide.md) · [Command reference](.agents/skills/chimera/references/cli.md) · [Migration tests](docs/validation29.md) · [Reporting tests](docs/validation281.md) · [Performance tests](docs/validation28.md)

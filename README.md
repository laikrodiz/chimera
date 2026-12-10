# Chimera

**One way of working for any AI coding agent, plus a strict checker that only says "done" when there is proof.**

AI agents often say a job is finished when it isn't. Chimera gives every agent the same written method (plain Markdown files) and a small Python program that checks the actual work. You get one clear answer: **VERIFIED**, **UNVERIFIED**, or **FAILED**.

It works with Codex, Claude Code, Antigravity, and other agents. It handles software, documents, procedures, research, and other business work. You don't need plugins, background services, or special links between folders.

**What's distinct in 1.4**

- **Any agent, one method.** Small bridge files point every agent at the same skill, and one Python verifier judges the proof.
- **Questions only when they matter.** Clear requests start right away. When a request is drafty, ambiguous, or `rigorous` with no spec, the agent first reads your project, then pauses once with a short **Intent Brief**: the goal, the boundaries, and at most three decisions, each with a recommended default.
- **Ceremony that fits the work.** Small fixes take a direct path. Risky work gets a recorded task with a locked goal. Teams can add a GitHub gate.
- **Rules that follow the files.** Rules can name the paths they apply to (`paths:`). Agents see them automatically, and can reorient mid-task with `impact --changed --situation "..."`.
- **Safe parallel work.** Two or more independent tasks run in parallel, each in its own isolated copy, once any interfaces they share are settled. Chimera stages them, lands them onto your files without losing your edits, verifies the result independently, and closes the batch together.
- **The right model for each helper.** Builders match the main agent's model. Routine test runs use a cheaper model, while rigorous, design, and security reviews get the main agent's top model in a fresh session.
- **Updates you can follow.** At each milestone (task planned, started, Verifier sent, trial recorded, verdict), the checker prints one `Tell the user:` line built from the saved records, and the agent passes it on in plain words. Updates no longer depend on how much of the method an agent happened to read.
- **Proof the builder can't fake.** In new software projects, code counts as checked only when a saved command check covers it, so a trial script goes into `tests/` instead of being thrown away. A manual check needs an independent Verifier by default; your own sign-off is marked `role: product-owner` and can't be recorded under an agent's or model's name.
- **One folder for Chimera's machinery.** A project gets one hidden `.chimera/` folder for the checker and its run state, and tasks live with the other records in `knowledge/tasks/`. There's no top-level `tools/`, `engine/`, or `tasks/` folder to collide with your own. `init --upgrade` moves older projects over once their open tasks are finished, and leaves a small forwarder so `python3 tools/chimera.py` keeps working.
- **Checks that can't be quietly bypassed.** A task still holding template placeholders can't start. Editing Chimera's own checker or skill files during a task shows up as a gap, even if Git ignores them. A restart reports what changed. A Verifier's observation counts only after a verifier brief at that exact version of the files. `start` also lists the records you haven't been shown yet.
- **No endless guessing.** When checks keep failing on new versions of the files (the same check, or different ones in turn), `finish` suggests stepping back to find the root cause. While diagnosing, the agent doesn't read code aimlessly: if reading doesn't narrow things down quickly, it reproduces the problem, sends a Scout, or asks you.

**On this page:** [How it fits together](#how-it-fits-together) · [How a request is handled](#how-a-request-is-handled) · [Aligning on intent](#aligning-on-intent) · [Multi-agent waves](#multi-agent-waves) · [The local loop](#the-local-loop) · [What the verdicts mean](#what-the-verdicts-mean) · [Examples](#walkthrough-examples) · [Staying lightweight](#staying-lightweight) · [Quick start](#quick-start)

---

## How it fits together

![Three layers: agent bridges lead every agent to one shared skill, whose router holds the intent gate, the routes, the helper roles, and a mid-task shift table, backed by 12 playbooks. An on-demand Router Eval, evals/router_eval.py, runs 11 scenarios to test that Claude Code or Codex follows SKILL.md; it is not an always check. The skill tells the agent when to run the Python verifier. The verifier reads chimera.yml and path-scoped rules, shows the status board, and ends every run in VERIFIED, UNVERIFIED, or FAILED.](docs/architecture.svg)

Chimera has three layers:

1. **Bridges.** These are small files that each agent reads when it opens the project. They all point to the same place.
2. **The skill.** This is the method itself, in `.agents/skills/chimera/`. A *skill* is a folder of instructions an agent loads when it needs them. Its router, `SKILL.md`, decides whether a request needs an Intent Brief and which route to take. Behind it are 12 playbooks and a table that says which one to open when the work shifts.
3. **The verifier.** `.chimera/chimera.py` runs your checks and gives the verdict. Its rules live in one file, `chimera.yml`, plus any path-scoped rules in your records.

Each agent finds Chimera like this:

| Agent | Reads first | Finds the skill at |
|---|---|---|
| **Codex** | `AGENTS.md` | `.agents/skills/chimera/SKILL.md` |
| **Antigravity** | `AGENTS.md` | `.agents/skills/chimera/SKILL.md` |
| **Claude Code** | `CLAUDE.md`, which loads `AGENTS.md` | `.claude/skills/chimera/SKILL.md`, a short pointer to the shared skill |
| **Other Agent Skills hosts** (for example OpenCode or Cursor) | `AGENTS.md` | `.agents/skills/chimera/SKILL.md` (check where your tool looks for skills) |

> Using Gemini CLI instead of Antigravity? Set `context.fileName` so it includes `AGENTS.md`.

---

## How a request is handled

![Decision tree: after orienting and reading the relevant files, the agent asks whether the request is clear and bounded. Clear requests start now; unclear ones pause once for an Intent Brief whose settled answers go into the task. Then chimera.yml picks the workflow. In local mode, small covered edits take the direct path, unless a critical path rule applies or checks keep failing across three or more revisions (one check or a mix), which sends the work to a recorded task. A recorded task with one ready task is built by the Lead directly; two or more disjoint tasks with frozen shared interfaces run as a parallel wave of Engineers. Local work ends in VERIFIED, UNVERIFIED, or FAILED. The optional GitHub gate ends in PASS or BLOCKED.](docs/decision-tree.svg)

Every request starts the same way. The agent reads `AGENTS.md`, `PROJECT.md`, and the skill, then looks at the files the request touches. Next it decides whether it understands what you want (see [Aligning on intent](#aligning-on-intent)). Clear requests start right away. Unclear ones get one short round of questions first. Then the work takes one of three paths.

- **Direct path: small, safe edits.** Use it for a typo, a small fix, or a routine cleanup. The agent edits the files and runs `finish`. No task file is needed. `finish` also lists any global policies and path-scoped rules that apply. If one of those rules is marked `critical: true`, it stops at **UNVERIFIED** and asks for a recorded task. If checks keep failing across three or more versions of the files (the same check, or different ones in turn), `finish` suggests stopping to open a recorded task.
- **Recorded task: new or risky work.** Use it for a new feature, work that spans several sessions, or anything a person needs to try. The agent writes down the goal first (`new task "Title" --owns ...`), locks it with `start`, and checks it at the end with `finish TASK-ID`. One ready task is built by the main agent (the *Lead*) directly. Two or more independent tasks run as a [parallel wave](#multi-agent-waves).
- **Protected GitHub gate (optional).** This is for teams and for agents working unsupervised. GitHub runs the checks itself, using the rules from your main branch, and blocks the merge until the right people approve.

**What "covered" means:** A *check* is a test Chimera runs, such as a link checker or your test suite. A file is *covered* when a check listed under `always` in `chimera.yml` watches it (through the check's `covers:` paths or the files it reads). If you change a file that no check watches, the direct path stops at **UNVERIFIED**. Chimera won't call work verified when nothing was checked.

**Path-scoped rules:** Rules, policies, and accepted decisions can list the paths they govern, for example `paths: ["src/billing/**"]`. Chimera then applies them where they matter:

- `context` and `start` load matching rules automatically.
- `finish` flags a rule that newly applies until someone reviews it and adds it to the task's `reconciled:` list.

**Reorienting mid-task:** When the work shifts (say, personal data enters scope or a dependency changes), the agent runs `impact --changed --situation "personal data now in scope"`. It prints the rules to follow for the changed files (`Must follow here`), the records to update (`Reconcile`), and the playbook sections to open next. If the request itself turns out to be vague or conflicting partway through, the agent goes back to intent alignment.

---

## Aligning on intent

Agents often build the wrong thing quickly. Chimera adds one short step before the work starts, but only when it's needed. Clear work isn't slowed down.

**First, the agent does its homework.** It reads `PROJECT.md`, the related records, and the files involved before it says anything. It never asks something the project already answers.

**Then it decides how much to ask:**

| The request is… | What the agent does |
|---|---|
| Clear and bounded (*"Fix the typo in the FAQ heading"*) | Restates it in one or two sentences and starts. |
| Mostly clear, with small gaps that are cheap to fix later | Restates it, lists its assumptions, and starts. |
| Drafty, ambiguous, or `rigorous` with no spec, or a new app or product with open choices about its look, platform, or architecture | Pauses **once** with an Intent Brief before creating tasks or editing files. |

**What an Intent Brief contains.** It's a short list of bullets, not an essay:

- **Why & outcome:** the real problem, and what "working" looks like. The agent separates your goal from your first idea of how to build it, and says so if a simpler path fits better.
- **Shape & non-goals:** concrete behavior, key edge cases, rules that must stay true, and what is deliberately left out.
- **Up to 3 decisive forks:** only questions whose answers change the design, the experience, or the scope. Each one comes with a **(Recommended)** default.
- **At most 1–2 optional ideas,** clearly labeled as optional. They show hidden assumptions; they never quietly grow the scope.

You can reply *"go with defaults,"* or talk through just the fork you care about.

**For example,** you ask for *"dark mode."* The agent reads the stylesheets first, then replies:

> Before I start, here's what I think you need:
>
> - **Why & outcome:** People reading at night want a dark screen. Working means every page is readable in dark mode, with no white flash on load.
> - **Shape & non-goals:** Follows the system setting and keeps text contrast readable. Not in scope: a custom theme editor.
> - **Decision 1:** Follow the system setting only, or also add a switch in Settings? **(Recommended: both)**
> - **Decision 2:** Include the emails we send? **(Recommended: not now; screens first)**
> - **Optional idea:** A high-contrast mode later, using the same colors.

You answer *"go with defaults."* The agent writes the agreed outcome, non-goals, and acceptance criteria into the task's `outcome`, `out_of_scope`, and `acceptance` fields (and into a `feature`, `rule`, or `decision` record if they outlive the task). Then `start` locks them. Nothing you settled is left only in the chat.

**When the agent skips the pause.** Even for an unclear request, there's no pause when you say *"just build it"* or *"use your judgment,"* when the agent is working on a `ready` task whose intent was already settled, or during an unattended run (`coordinate/autonomous`).

---

## Multi-agent waves

![Multi-agent waves: ready sends a single task to the Lead, who builds it directly, and sends two or more disjoint tasks with frozen shared interfaces to parallel Engineers in isolated Git worktrees. Each Engineer's brief lists the other active tasks in the wave. Finished work is staged with integrate into a run-owned checkout, landed onto main with land, tested on the landed snapshot by a fresh Verifier whose model tier matches the task, recorded with observe --revision, and closed together with wave finish, which unlocks Wave 2.](docs/parallel-waves.svg)

On `standard` and `rigorous` work, Chimera splits work across helper agents on its own when it pays off. You don't need to opt in. Small, reversible edits (`lightweight`) stay with one agent.

A *wave* is a batch of tasks that can run at the same time because they don't touch the same files. Each task declares the files it owns with `owns:`.

Separate files aren't enough on their own, though. Two tasks can own different files and still depend on the same API, data format, or rule that must hold at runtime. Before a wave starts, the Lead settles those shared interfaces in a record (an `ARCH`, `DEC`, or `RULE` record, or the task bodies). If an interface is still changing, the Lead runs the tasks one after another instead, using `depends_on:`.

1. **Pick the wave.** `ready TASK-001 TASK-002` checks which tasks can start. Each task already carries its settled intent in `outcome` and `acceptance`. With **one** ready task, the main agent (the *Lead*) builds it directly, with no helper overhead. With **two or more** tasks whose `owns:` paths don't overlap and whose shared interfaces are settled, it starts a parallel wave.
2. **Lock and build.** `start TASK-001 TASK-002` locks every goal and `owns:` list on one snapshot. Each *Engineer* builds one task in its own isolated Git worktree (a separate copy of the project). Its brief (`brief TASK-ID --role engineer`) lists the other active tasks in the wave, with their IDs, titles, `owns:` paths, and outcomes, plus a reminder to stick to the settled interfaces and flag any assumption to the Lead.
3. **Stage safely.** `integrate <worktree> --task TASK-ID` confirms the task was started and its changes stay inside `owns:`. It then merges them into a separate run-owned checkout (`.chimera/local/worktrees/<run>`, branch `chimera/integrate-<run>`). Your main files stay untouched.
4. **Land.** `land` applies the staged run to your main working copy. It keeps your unrelated edits, refuses to overwrite ignored files, and removes clean worker copies. If your main checkout moved in the meantime, `land --abort` discards the staged run safely so you can integrate again.
5. **Verify independently.** A fresh *Verifier* tests the landed files and records trials with `observe ... --by verifier --revision <rev>`. The revision tag means a trial no longer counts once the files change. The Verifier's model is matched to the job (see the table below).
6. **Close the wave.** `finish TASK-001 TASK-002` runs shared checks once, judges each task only on its own `owns:` files, and marks the wave `accepted`. That unlocks Wave 2. Commit Wave 1 first (or use `land --commit`) so Wave 2's worktrees start from Wave 1's files.

| Role | What it does | When it runs | Model |
|---|---|---|---|
| **Lead** (main agent) | Plans, assigns IDs, builds single tasks, runs `integrate` → `land` → `finish` | Always | Your primary model |
| **Engineer** | Builds one started task inside its `owns:` paths, in an isolated worktree | 2+ disjoint ready tasks with settled shared interfaces | Same model and effort as Lead |
| **Scout** | Read-only mapping of files, interfaces, and evidence (`brief --role scout --question "..."` works before any task exists; Lead owns root-cause diagnosis and design judgment) | Unfamiliar code or tooling | One tier lower, medium effort |
| **Maintainer** | Writes and reconciles `knowledge/**` and `PROJECT.md` | Before `start` and before `finish` | One tier lower, medium effort |
| **Verifier** | Independent, read-only testing of the landed files | Independent proof or real runtime/browser trials | Matched to the task, always a fresh session: 1–2 tiers lower at medium effort for scripted tests and routine trials; the Lead's tier at high effort for `rigorous` work, `verify/review`, `security/*`, `design/*`, or complex architecture or correctness review |

Helpers stay with the Lead's model provider. The Verifier switches to another provider only when you name or approve one. There is still just one Verifier role; `brief TASK-ID --role verifier` states which tier the task needs. Independent certification always gets a fresh Verifier. If a Verifier session is reused for a quick follow-up, its tier must meet the task's needs, so a cheaper Verifier never stands in for a top-tier review.

**Guards that keep a wave honest**

- **Frozen `owns:`.** `check-scope TASK-ID` and `integrate` reject files outside a task's `owns:`.
- **Sibling-scoped evidence.** `finish` flags `changed outside owns` unless an active or verified sibling task in the same wave owns that file.
- **Delivery guard.** `move TASK-ID delivered` waits until every file a sibling covered for it is verified.
- **Sibling-aware briefs.** Each Engineer's brief names the other active tasks in the wave and what they own, so shared interfaces don't drift apart unnoticed.

**Helpful commands:** `status` prints the run board (waves, ready and blocked tasks, the staged run, plus `Needs you` and `Needs me`). `brief TASK-ID --role engineer|verifier|maintainer` prints a compact, self-contained assignment. `ready --all --slots N` caps how many tasks run at once.

If a host has no subagent tool, Chimera runs the same waves one after another.

---

## The local loop

![The local loop: before step 1, settled intent goes into the task's outcome and acceptance. Then doctor, context, start, build and reorient, finish. finish leads to one of three outcomes: record a real trial against the current revision and run finish again, restart on purpose and build again, or VERIFIED. Automatic guards include revision-aware failure streaks, counted for each check and across checks, that point repeated failures to root-cause diagnosis.](docs/lifecycle.svg)

Before step 1, the task already holds what was agreed: its `outcome`, its `out_of_scope` list, and its `acceptance` criteria (from an Intent Brief, if one was needed). A recorded task then moves through five steps:

| Step | Command | What it does |
|---|---|---|
| 1 | `doctor` | Checks that the setup is healthy. It only reads and never changes anything. |
| 2 | `context TASK-ID` | Shows the agent only the rules and notes this task needs, including path-scoped rules that match its files. |
| 3 | `start TASK-ID [TASK-ID ...]` | Saves the goal, the `owns:` list, the checks, and the starting files, so the goal can't be quietly weakened later. |
| 4 | *(build & reorient)* | The agent does the work (or hands 2+ independent tasks to parallel Engineers) and runs `impact --changed --situation "..."` when the work shifts. |
| 5 | `finish TASK-ID [TASK-ID ...]` | Runs every check (shared checks run once per wave) and gives a verdict. |

Some goals need a real person or an independent Verifier to try something, like a newcomer following a guide. Record what actually happened:

```sh
python3 .chimera/chimera.py observe TASK-ID AC-ID pass "what happened" --by <who> --revision <rev>
```

Get `<rev>` from `status TASK-ID` or `brief TASK-ID --role verifier`. If the files changed since then, Chimera rejects the observation. Who may record it depends on the criterion's `role:`:

- **No `role:`, `role: verifier`, or any role that isn't a human sign-off** (the default since 1.3.7): an independent Verifier. Chimera requires `--revision` and a `--by` that names a verifier or reviewer (or a `chimera.yml` principal with the `verifier` role), and it always rejects Lead or builder self-attribution such as `lead`, `builder`, `engineer`, `author`, or `self`.
- **`role: product-owner`** (or your policy's contract or human role): a real person's sign-off. Chimera rejects agent, model, and builder names such as `Codex`, `Claude Code`, `gpt-…`, or `lead`, so an agent can't sign off for you.

Never record a trial that didn't happen.

**Code needs a saved check.** `init --kind software` writes `coverage: {code_requires_command_check: true}`. With it on, a manual criterion's `covers:` or `evidence:` no longer counts as a check for changed files. Code has to be covered by a passing command check, so save the browser, CLI, or API trial script in `tests/` and list it under `always`. Put walkthrough notes and other evidence files under `evidence/`, which `init` excludes. Existing projects keep the old behavior until they turn the setting on.

If the goal itself really changes, restart the task with `start --restart TASK-ID --reason "..."`. The old version is archived, and the reason shows in every later report. Run `status` at any time for the full run board.

**When checks keep failing.** `finish` counts how many *versions of the files* have failed in a row. It keeps two counts: one for each check, and one for any failing check, so bouncing between two different failures still adds up. Running `finish` again on unchanged files doesn't add to either count, so the numbers reflect real attempts at a fix:

- **The same check, 2 in a row:** `finish` tells the agent to stop guessing and open `diagnose/root-cause`.
- **3 or more in a row** (the same check, or different checks in turn): if the agent is still chasing the same cause, or the failures share one, it should stop making speculative edits, write the ruled-out ideas into the task's notes (so they survive a context reset), and test the underlying assumption directly or ask for an independent review. On the direct path, open a recorded task first.

These hints are a signal to step back, not proof that the agent is stuck, and they never change the verdict. Inside `diagnose/root-cause`, the agent also limits how long it just reads code. If reading doesn't quickly narrow down where the problem is, it runs a small reproduction or trace, sends a read-only Scout to map the real callers, or asks you to confirm the right area.

---

## What the verdicts mean

![VERIFIED means everything was checked and passed. UNVERIFIED means nothing broke but proof is missing, for example an uncovered file, a critical path rule, a missing trial, or a change outside owns. FAILED means something was checked and failed. A footer explains that finish counts failing revisions, for one check or across checks, and adds a hint toward root-cause diagnosis that never changes the verdict, and that files watched by a failing check are reported under FAILED, not as uncovered.](docs/verdicts.svg)

- **VERIFIED:** Everything that should be checked was checked, and it all passed. It doesn't prove your tests cover every case.
- **UNVERIFIED:** Nothing failed, but some proof is missing. Maybe a changed file has no check, a required trial hasn't happened yet, a `critical: true` rule applies, or a task changed files outside its `owns:`. It doesn't mean your work is broken.
- **FAILED:** Something was checked and it failed, or the locked goal was weakened. Fix the cause and run `finish` again. A file watched by a failing check still counts as checked, so it's reported under the failure, not also as "no check covers this file."

The *exit code* is the number a program reports when it stops. It lets scripts tell the verdicts apart: `0` means VERIFIED, `1` means UNVERIFIED or FAILED, and `2` means the command was used wrongly or context was incomplete.

---

## Walkthrough examples

> These examples are illustrations. They show what you would see in a typical project. The example projects are not included in this repository.

### Example A: three small edits, three different answers

Imagine a help guide in `guide/`. Two checks watch it: one for formatting and one that tests every link.

| You change… | Chimera says | Why |
|---|---|---|
| A typo in `guide/faq.md` | **VERIFIED** | A check covers the file and everything passed. No task file was needed. |
| A link in `faq.md` so it points to `faqs.md`, a file that doesn't exist | **FAILED** | The link check found the broken link. |
| A new file, `marketing/launch.md` | **UNVERIFIED** | Nothing failed, but no check watches this file. Chimera names the file so you can add a check for it or exclude it on purpose. |

```sh
python3 .chimera/chimera.py finish
```

### Example B: a guide that needs a real person to test it

Imagine a customer onboarding guide, recorded as task `TASK-001`. It must contain the exact refund wording. A newcomer must also be able to follow it; that is criterion `AC-2`. A *criterion* is one condition the work has to meet.

1. `context TASK-001` shows the agent only the rules and playbook sections this task needs.
2. `start TASK-001` locks the goal, the `owns:` list, and the starting files.
3. The agent writes the guide. `finish TASK-001` runs the automatic checks: required sections, required wording, links, and word count. One check uses a deliberately broken sample with the refund wording removed. That check must fail on the sample, which proves it really looks. All the checks pass, but the result is **UNVERIFIED** because nobody has tried the guide yet.
4. A real newcomer follows the guide. You record what happened against the current revision (from `status TASK-001`), then finish:

   ```sh
   python3 .chimera/chimera.py observe TASK-001 AC-2 pass "Newcomer completed setup in 8 minutes" --by sam --revision <rev>
   python3 .chimera/chimera.py finish TASK-001    # VERIFIED, and the task is marked accepted
   ```

5. If someone edits the guide later, the old trial no longer counts. `status TASK-001` reports it as stale, and `finish` returns **UNVERIFIED** until someone tries the guide again. Edits to unrelated files outside `TASK-001`'s `owns:` leave it current.

### Example C: the GitHub gate stops shortcuts

For a shared repository, or for agents working unsupervised, set `workflow: github` in `chimera.yml`. Then copy [chimera-gate.yml](integrations/github/chimera-gate.yml) to `.github/workflows/`. GitHub then checks every pull request using the trusted rules from your main branch, not the copy inside the pull request.

| What the agent tries | Gate result |
|---|---|
| Approves its own pull request | **BLOCKED**. Self-approval never counts. |
| Commits a fake "passed" file | **BLOCKED**. The gate ignores it and runs the checks itself. |
| Weakens a test so it always passes | **BLOCKED**. It needs a verifier's approval, and the deliberately broken sample now slips through, which shows the test can no longer catch problems. |
| Changes a business rule instead of fixing the code | **BLOCKED**. It needs the product owner's approval. |
| Makes an honest change that an independent reviewer approves | **PASS** |

---

## Staying lightweight

Agents don't read the whole method at once. They read `SKILL.md`, then open **one section of one playbook** for the step they're on. When the work shifts, they switch using `SKILL.md`'s shift table or `impact --changed --situation "..."`. An automated test makes sure every playbook section can be reached, so working memory stays small without losing anything. `SKILL.md` itself is about 1,260 words.

| Playbook | Open it for |
|---|---|
| [knowledge](.agents/skills/chimera/references/knowledge.md) | Starting or resuming, mid-task impact, decisions, reconciling records |
| [product](.agents/skills/chimera/references/product.md) | Aligning on intent (the Intent Brief), business value, scope, priorities and effort ranges, user experience |
| [design](.agents/skills/chimera/references/design.md) | Rules, processes, contracts, state, architecture choices. Before coding a non-trivial boundary, sketch two different shapes and keep the one where one place owns each piece of state and callers need to know the least. |
| [security](.agents/skills/chimera/references/security.md) | Threats, privacy, secrets, supply chain, risk |
| [plan](.agents/skills/chimera/references/plan.md) | Splitting work, dependencies, shared interfaces, acceptance criteria |
| [build](.agents/skills/chimera/references/build.md) | Writing code or documents, refactoring, migrating, automating. Documents follow a short plain-prose checklist: plain words, active voice, one idea per sentence, and no stock AI phrases. |
| [verify](.agents/skills/chimera/references/verify.md) | Tests, real-world trials, reviews, formal checks |
| [diagnose](.agents/skills/chimera/references/diagnose.md) | Finding root causes (without endless code reading), measuring, checking numbers |
| [coordinate](.agents/skills/chimera/references/coordinate.md) | Multi-agent waves, model tiers for each helper, competition, unattended runs |
| [deliver](.agents/skills/chimera/references/deliver.md) | Commits and pull requests, releases, rollouts, handover. Reports and handover notes use the same plain-prose checklist as documents. |
| [operate](.agents/skills/chimera/references/operate.md) | Readiness and signals, incidents, postmortems, measuring outcomes |
| [improve](.agents/skills/chimera/references/improve.md) | Structural prevention, evaluating prompts and models, skill updates |

**Testing the router.** The `always` checks confirm that every link works and every playbook section can be reached. They can't show that a real agent follows the router. When you change `SKILL.md`, a playbook, or the model, run the Router Eval:

```sh
python3 evals/router_eval.py --runner claude --model claude-sonnet-5-5 --runs 2   # or: --runner codex
python3 evals/router_eval.py --runner claude --model claude-sonnet-5-5 --control  # same scenarios, no Chimera
```

It runs a real Claude Code or Codex session in a throwaway repository for each of 11 scenarios. Each scenario checks one routing rule: staying out of a project that uses another workflow, the direct path for a tiny fix, the Intent Brief pause, the same pause on a drafty greenfield app in an empty initialized repository, *"just build it,"* a critical auth rule, a secret found mid-task, a single task the Lead builds, a wave with an unsettled shared interface, a discussion with no edits, and a fix that keeps failing. Scenarios that edit files are graded on real file and CLI outcomes (diffing against the initial commit, reading `finish.json`, and checking that a tiny fix ends `verified` or that the auth rule produced a recorded task or left the file untouched and named the rule). Every scenario where the expected behavior is a reply (drafty intent, the drafty greenfield app, brainstorming discussion, and the four *"do not edit"* scenarios) also checks the reply text for the expected routing guidance. Correctness and playbook read budgets are reported separately so reading an extra reference file doesn't hide a correct security or routing decision. Each session disables auto-loading of your user-level skills, MCP servers, and settings, and reports tokens and cost per run; note that the Claude runner uses `bypassPermissions` inside a temporary directory and is not a process sandbox (files outside the repo remain readable on disk).

Results on `claude-sonnet-5-5` for the 1.3.5 suite of 10 scenarios (re-derived from the stored run logs under the separated correctness and budget counters):

- **With Chimera, two runs each (20 trials):** 18 of 20 passed correctness, 18 of 20 stayed within the per-scenario playbook read budget, and 16 of 20 met both. Seven scenarios passed both runs cleanly; the secret found mid-task and the single Lead-built task passed one of two runs each. On the critical auth rule, the agent caught `RULE-001` and opened a recorded task both times (passing the recorded-task check 2/2, though task `finish` returned `failed` both times and each run opened four or more reference files). Agents opened 1.25 unique playbooks per run on average, using 285k input, 1.47M cached, and 30.7k output tokens, for $1.59 (about $0.08 a run).
- **Bare agent (`--control`, 10 trials):** `--control` is a **discrimination check**, not a framework-neutral engineering benchmark: four of the 10 scenarios cannot pass by construction once Chimera is stripped (they require `finish.json` or `chimera.py`), and two route scenarios depend on no Chimera install being reachable (an earlier control run before stripping Chimera mentions from prompts and `PROJECT.md` scored 3 of 10 by reading `~/.agents/skills/chimera/references/diagnose.md` from disk). Once those references were stripped, the bare agent scored 2 of 10—passing the two no-Chimera guards (staying out of another workflow, brainstorming with no edits) and going **0 of 2** on the two behavioral tests a bare agent could pass (it wrote code immediately on the drafty request, and edited `TTL_SECONDS` without checking `RULE-001` or running tests). All 10 control runs used 88.4k input, 600k cached, and 12.1k output tokens, for $0.53 (about $0.05 a run).
- **Greenfield scenario:** `greenfield_drafty_app`, added in 1.3.6, passed one run on `claude-sonnet-5-5` ($0.08) and, on 1.3.7, two of two runs on Codex. Each time the agent opened only the `product.md` playbook, replied with an Intent Brief, and created no files or tasks. These are smoke checks, not rates; the figures above have not been re-run on the 11-scenario suite.
- **A real 1.3.7 project run (not part of the eval):** asked in Codex to *"use chimera to build a stylish handheld tracker"* in an empty folder, the agent paused with an Intent Brief and one decision, relayed each `Tell the user:` milestone, saved a headless-Chrome acceptance test as `tests/trial.cjs` under `always`, and finished VERIFIED on that test. Before 1.3.7, two runs of the same prompt skipped the brief, and one reached VERIFIED on a single manual observation with its test script left in `/tmp`.

The eval calls a paid model, so it isn't an `always` check; `unit-tests` covers only its offline parts. `--runs N` repeats each scenario and reports correctness and read-budget rates separately, `--control` strips Chimera's files for the discrimination check, `--max-budget-usd` caps Claude spend per scenario (default $0.50), `--list` shows the scenarios, and `--scenarios` runs some of them.

### Plain-English updates

While it works, the agent reports at each milestone and doesn't pass on its helpers' chatter. Each update is a short lead-in followed by bullets you can scan, not a wall of text. The checker helps: `new task`, `start`, `brief`, `observe`, and `finish` each end with one `Tell the user:` line (the task, the files it owns and its success criteria, the Verifier being sent, the recorded trial, or the verdict with its evidence and gaps), and the agent relays it in plain words. `brief` prints this line separately (on stderr), so it isn't pasted into a helper's instructions.

1. **Open:** who needs what, and what must stay true, in one or two sentences. If the request is unclear, this is where the Intent Brief appears.
2. **Before a wave:** one bullet per helper: its role, task ID, the files it owns, and its focus.
3. **As work lands or shifts:** one bullet per finished helper, key design choice, or change of route.
4. **When blocked:** the choice, its recommendation, and the consequence.
5. **At close:** the result, the evidence for each criterion, updated records, and any gaps.

### 17 steering principles

The [principles](.agents/skills/chimera/references/principles.md) are short names you can use to redirect an agent in one sentence. For example: *"use Subtract Before You Add"* or *"apply Attack the Premise."* An agent names a principle only when it actually changed a decision, never just to look thorough.

- **Scope and design:** Laziness Protocol · Subtract Before You Add · Foundational Thinking · Redesign from First Principles · Attack the Premise · Minimize Reader Load · Experience First · Exhaust the Design Space · Build the Lever
- **Architecture and state:** Model the Domain · Boundary Discipline · Make Operations Idempotent · Separate Before Serializing
- **Verification and improvement:** Prove It Works · Fix Root Causes · Explain the Number · Encode Lessons in Structure

---

## Quick start

You need **Python 3.10 or newer** and **PyYAML** (`>=6.0,<7.0`).

### Check this repository

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python .chimera/chimera.py doctor
.venv/bin/python .chimera/chimera.py finish
```

If PyYAML is already installed, you can run `python3 .chimera/chimera.py ...` directly. On Windows, use `py -3` or `python` if `python3` doesn't work.

### Use Chimera in a new project

1. Initialize the project. Choose `software`, `document`, `process`, `research`, or `general`:

   ```sh
   python3 /path/to/chimera/tools/chimera.py --root . init --kind software
   ```

   This writes `chimera.yml`, `PROJECT.md`, and the agent bridges. When you run it from a separate Chimera copy, it also copies `.chimera/chimera.py`, `.chimera/chimera_engine/`, and `.agents/skills/chimera/` into your project. Add `--no-bootstrap` to skip that copy.

   Chimera keeps its own machinery in one hidden folder, `.chimera/`: the checker (`.chimera/chimera.py`, `.chimera/chimera_engine/`) is committed with the project, and `.chimera/local/` holds per-machine run state that Git ignores. Your records live in `knowledge/`, with tasks in `knowledge/tasks/`.

2. Describe your project in `PROJECT.md`. In `chimera.yml`, add real checks under `checks` and list them under `always`. Give each command check `covers:` paths that say which files it watches.
3. Check the setup:

   ```sh
   python3 .chimera/chimera.py doctor
   ```

4. Open the project in Codex, Claude Code, or Antigravity and ask for work.

### Upgrade or add bridges in an existing project

If the project already has a `chimera.yml`, don't run `init --kind`. Instead, upgrade the engine, CLI, and skill files from a newer Chimera copy. This keeps `chimera.yml`, `PROJECT.md`, `tasks/`, `knowledge/`, and your custom templates, and tasks started under 1.2.0 or earlier still finish correctly. Running it twice is safe. Projects from before 1.4 have `engine/chimera_engine/` and `tools/chimera.py`; the upgrade moves them into `.chimera/` once no started task is waiting for a VERIFIED finish, and leaves a small `tools/chimera.py` that forwards old commands. An existing `tasks/` folder stays where it is.

```sh
python3 /path/to/newer/chimera/tools/chimera.py --root . init --upgrade
python3 .chimera/chimera.py doctor
```

To add only missing agent bridge files (`AGENTS.md`, `CLAUDE.md`, `.claude/skills/chimera/SKILL.md`) and recommended `.gitignore` entries:

```sh
python3 .chimera/chimera.py init --bridges
python3 .chimera/chimera.py doctor
```

### Optional: GitHub protected gate

```sh
python3 .chimera/chimera.py init --workflow github --kind software   # or: --solo YOUR_GITHUB_LOGIN
python3 .chimera/chimera.py codeowners > .github/CODEOWNERS
```

Then copy [integrations/github/chimera-gate.yml](integrations/github/chimera-gate.yml) to `.github/workflows/chimera-gate.yml`. On your protected branch, require **both** the `gate-governance` and `gate-checks` status checks. The pull request's own code runs in a separate job without a GitHub token. The [GitHub guide](.agents/skills/chimera/references/guide.md) has the details.

---

**More:** [Agent entry point](AGENTS.md) · [All commands](.agents/skills/chimera/references/cli.md) · [Multi-agent protocol](.agents/skills/chimera/references/coordinate.md#delegate) · [Steering principles](.agents/skills/chimera/references/principles.md) · [Record model](.agents/skills/chimera/references/records.md) · [Kinds of project](.agents/skills/chimera/references/kinds.md)

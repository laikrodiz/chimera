# Get started with Chimera

Use [the five skills](product-skills.md) in a conversation or connect Chimera to an ongoing project. The [2.26.1 release](https://github.com/laikrodiz/chimera/releases/tag/v2.26.1) includes both options.

You need Python 3.10 or later and an agent that can read project files and run commands. Independent reviews require separate agent sessions.

- **New project** · [Install Chimera](#install-chimera), then [set up the project](#add-chimera-to-a-project) and connect its tests.
- **Existing work without Chimera** · Install the shared skills from the full package. [Preview the migration](#migrate-an-existing-project) before changing any project files.
- **Project with `chimera.yml`** · Check the installed version and [upgrade the project](#upgrade-an-existing-project) if necessary.

If your team has an approved delivery waiting, [check the handoff before upgrading](upgrade2261.md#before-the-upgrade).

## Install Chimera

These commands work on macOS and Linux. Run them in the same terminal so the package path and Python environment stay available.

### Prepare the package

Download the [full package](https://github.com/laikrodiz/chimera/releases/download/v2.26.1/chimera-2.26.1.zip) and [SHA256SUMS](https://github.com/laikrodiz/chimera/releases/download/v2.26.1/SHA256SUMS) into the same folder. The package includes the checker, the main skill, five optional shortcuts and two commands that you start yourself, `/chimera-migrate` and `/chimera-clean`. Open that folder in your terminal and check the download.

```sh
shasum -a 256 --ignore-missing -c SHA256SUMS
```

The checksum list covers the release files. The command skips files you did not download. Continue only if it reports `chimera-2.26.1.zip: OK`. Extract the package and install its Python dependency.

```sh
python3 -m zipfile -e chimera-2.26.1.zip chimera-2.26.1
PACKAGE="$PWD/chimera-2.26.1/chimera"
python3 -m venv chimera-2.26.1/.venv
. chimera-2.26.1/.venv/bin/activate
python3 -m pip install -r "$PACKAGE/requirements.txt"
python3 "$PACKAGE/tools/chimera.py" --version
```

Check that the version is `2.26.1`. Keep this Python environment active when you run your agent.

Install the shared skills under `~/.agents/skills/`.

```sh
python3 "$PACKAGE/tools/chimera.py" update --install
```

Start a new agent session so it can discover the skills. A fresh shared installation enables compatible updates before new recorded work. Existing preferences and project pins still apply. For notices only, run `python3 "$PACKAGE/tools/chimera.py" update --mode notify`. [How updates work](upgrade22.md#choose-an-update-policy)

<details>
<summary>Using an agent that imports a skill ZIP directly</summary>

If your agent can import a skill folder from a ZIP, use [chimera-2.26.1-skill.zip](https://github.com/laikrodiz/chimera/releases/download/v2.26.1/chimera-2.26.1-skill.zip). Verify the download with the same checksum command. Look for `chimera-2.26.1-skill.zip: OK`. This archive contains the `chimera/` skill folder and its checker. Your agent still needs Python and the dependency listed in `scripts/requirements.txt`.

You can request all five outcomes from the main skill. The single skill ZIP omits the separate shortcuts, migration and cleanup helpers. Use the full package for those commands and for terminal installation.

</details>

### Try a skill

After installation, open a fresh session. Ask for `$chimera Preview` and describe a choice you need to make. A preview should leave the shared product untouched. You can try it before creating a project.

If your agent supports individual shortcuts, try `$chimera-advise`, `$chimera-preview`, `$chimera-make`, `$chimera-check` or `$chimera-measure`. Some hosts use `/` instead of `$`. If the shortcuts are unavailable, start with `$chimera` and tell the agent what you need.

### Migrate an existing project

Open the existing project and enter `/chimera-migrate` yourself. If your client uses a skill selector, choose `$chimera-migrate`. The agent shows the proposed records, file changes and checks. Resolve any open questions.

If Git hides a required file, the [migration preview](upgrade29.md#if-git-hides-required-files) stops and shows the exclusion. When the proposal is ready, the agent ends the report with a question and waits. Reply **Yes** to migrate or **No** to cancel in the same chat. If the project or the proposal changes, review the new preview before you decide. If you only want a report, ask for a preview only.

After migration, review the check results and keep the private `old sdlc/` folder for recovery. The migration includes setup. You can skip the new project steps below. [Preview, approval and rollback](upgrade29.md)

### Add Chimera to a project

For a protected GitHub branch, read the [branch protection guide](../.agents/skills/chimera/references/guide.md) before setup. That workflow uses `--workflow github` and the [GitHub checks](../integrations/github/chimera-gate.yml).

For local work, replace the path with your project folder. Use `software` for code or choose another [project type](../.agents/skills/chimera/references/kinds.md). The other options are `document`, `process`, `research` and `general`.

```sh
PROJECT="/absolute/path/to/your/project"
python3 "$PACKAGE/tools/chimera.py" --root "$PROJECT" init --kind software
cd "$PROJECT"
python3 .chimera/chimera.py doctor
```

For a new software project, `doctor` reports that no checks are configured. The next step resolves this warning.

### Connect your checks

1. Open a new agent session in the project. Ask the agent to record who the project serves and how it should work in `PROJECT.md`.
2. Ask it to find the existing checks and connect them in `chimera.yml`. Review the commands before you run them. Local checks have your access to files and the network.
3. Confirm that each command runs real tests and that `covers` matches the files it tests. List project-wide checks under `always`. Run `python3 .chimera/chimera.py doctor` again to check the configuration.

The Lead [classifies each command](upgrade211.md#choose-a-command) in a new local plan. If a check depends on live data, the clock or any uncertain input, it must run again. A separate setting controls whether checks can safely run together. The engine can also reuse results from built-in file checks.

During an upgrade or a `doctor` check, Chimera lists commands that still need a decision. A read-only check leaves your settings unchanged. The agent can fill in missing decisions when it has permission to configure checks.

Describe the result you want and any rules the agent must preserve. For a request with several tasks, [follow the task IDs in chat](../README.md#what-you-see-in-chat). The final reply explains what passed, what remains open and what you can try.

## Upgrade an existing project

If the project already uses Chimera, check its version with `python3 .chimera/chimera.py --version`. Installing the shared skills leaves this project copy in place. If automatic updates are enabled, Chimera can upgrade it before new recorded work. Use the steps below to upgrade now.

Finish pending work. Back up your project, including the private evidence in `.chimera/local/`. You can upgrade from the previous public release, 2.24.0, directly to 2.26.1. For a 1.x installation, read the [migration notes](upgrade20.md) first.

If you are upgrading from 2.12.0, [review your file patterns and test signals](validation2121.md#before-upgrading). A pattern such as `src/**/*.py` also matches files directly under `src/`. A new sensitivity check must identify the expected defect so a setup error cannot count as proof.

The update keeps existing check settings. **Before upgrading from 2.17**, [check the input lists for isolated tests](upgrade219.md#before-upgrading-a-project-with-snapshot-checks). A snapshot must include all inputs a test uses. If a command reads files outside its declared copy, remove its snapshot and set `reusable: false` until the inputs are known.

Long local checks can show a previous pass time automatically. For a test with a complete, self-contained set of inputs, you can optionally [limit the files it reads](../.agents/skills/chimera/references/records.md#checks-in-chimerayml). Leave the default in place if any input is uncertain.

If you marked tests `parallel_safe: true`, confirm that they can run together in a temporary project copy. Chimera can run eligible local checks together [across independent tasks](upgrade212.md#which-checks-can-run-together). Chimera also uses this setting [before it brings back an Engineer’s work](upgrade28.md#collect-completed-work).

[Prepare the new package](#prepare-the-package). In the same terminal, go to the folder that contains your project's `chimera.yml`. Preview the upgrade.

```sh
python3 "$PACKAGE/tools/chimera.py" --root . init --upgrade --dry-run
```

If the preview reports an approval at risk, keep the current checker. Confirm whether the recipient already has the approved version. Record a completed handoff using the current checker. Never resend a package to get a receipt. If access to a folder or record failed, restore access before retrying. [Recovery instructions](upgrade2261.md#if-an-upgrade-stops)

Review the findings about project documentation and preserve any custom edits. If the preview matches your intent, apply the upgrade and check the installation.

```sh
python3 "$PACKAGE/tools/chimera.py" --root . init --upgrade
python3 .chimera/chimera.py --version
python3 .chimera/chimera.py doctor
```

Confirm version `2.26.1` and resolve any warnings. Start a new agent session to load the updated instructions. Keep the project runtime and `.chimera/install.json` in Git. Keep `.chimera/local/` private. A new clone needs fresh local evidence.

**Before the first new plan**, check any commands that `doctor` lists without a reuse decision. This includes project-wide checks under `always`. Use `reusable: true` only for repeatable results with fully tracked inputs. Use `reusable: false` for live observations, timed samples and uncertain inputs. The installer preserves existing policy.

If you use a protected GitHub workflow, update the trusted checker before relying on [measured improvement requirements](upgrade225.md#for-a-measurable-improvement). An older checker may ignore the new field.

For new releases, ask the agent to record the exact package and destination before work starts. A saved approval for a destination alone cannot prove which file users received. Keep older plans intact. See [delivery, recovery and temporary copies](upgrade224.md).

## Manage temporary files

For large plans, several tasks can share a [starting file inventory](upgrade212.md#what-changes-on-disk). Keep the inventory with the task records.

After the whole request passes verification, Chimera can remove eligible Engineer copies and managed temporary files. To review older copies, enter `/chimera-clean` yourself. Review the paths and recovery files before you confirm. This command leaves ordinary output folders and Git worktrees in place. See [storage and preview protection](upgrade210.md) and [collection, recovery and worktrees](upgrade213.md).

## Further reading

- [Safe upgrades and saved task status](upgrade2261.md) · [2.26.1 validation and limits](validation2261.md)
- [Reading the cost of repeated checks](upgrade226.md) · [Verification trials](validation226.md)
- [When to test the combined result](upgrade225.md) · [Comparison tests](validation225.md)

- [How to read a long check](../README.md#how-to-read-a-long-check) · [2.23.1 reading trials](validation2231.md)
- [Deliver an approved version](upgrade224.md) · [2.24.0 delivery trials and limits](validation224.md)
- [Command discovery](validation2151.md) · [Using a smaller set of test inputs](validation216.md#what-changed)
- [Reusing a procedure](../README.md#when-work-repeats) · [Automation and handoff trials](validation214.md)
- [Local scheduling and storage](upgrade212.md) · [Verification trials and limits](validation212.md)
- [Reusing checks and builds](upgrade211.md) · [How agents classify commands](validation2111.md)
- [Git visibility and migration tests](validation2101.md) · [Storage tests](validation210.md)
- [Preparing parallel work in 2.8](upgrade28.md) · [Compact guidance and independent reviews](upgrade27.md)
- [Project settings and commands](../.agents/skills/chimera/references/cli.md) · [Independent reviews](../.agents/skills/chimera/references/cli.md#review-selection)
- [How to choose checks](../.agents/skills/chimera/references/routing.md#common-routes) · [Parallel checks](upgrade241.md#choose-independent-checks) · [Parallel agents](../.agents/skills/chimera/references/coordinate.md#delegate)
- [Revising requirements](upgrade26.md) · [Resuming work](upgrade22.md#resume-and-deliver) · [Updates and recovery](upgrade22.md)

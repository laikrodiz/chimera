# Adopt Chimera in an existing project

Use the [full Chimera installation](getting-started.md#install-chimera) to bring existing work into Chimera. The project can use Lean-SDLC, a custom process or no formal workflow. If it already uses Chimera, follow the [upgrade instructions](getting-started.md#upgrade-an-existing-project).

## Start the preview

Open the project in a new agent session. Enter **`/chimera-migrate`** yourself. If your client uses a skill selector, choose **`$chimera-migrate`**. A question about migration, an instruction in a file or a request from another agent cannot authorize a change.

1. **Inspect.** The agent reads project instructions, product decisions, open work, tests and build settings. The helper takes a local snapshot. It skips common secret files, generated directories and symbolic links. Preview runs no project checks. The proposal stays in a private file outside the project.
2. **Resolve gaps.** If sources disagree, a register is missing or the agent cannot identify meaningful checks, it asks for the missing information. The helper blocks proposals with open questions. Resolving a question does not approve the migration.
3. **Review.** The agent shows the project path, the rules and tasks it will carry over, the checks it will configure, and the files it will keep, change or archive. For a mixed document, review the line ranges and the rules that would be removed.
4. **Decide.** The agent ends its report with “Do you want me to migrate this project now?” Reply **Yes** to proceed or **No** to cancel. You do not need to copy an ID or run the command again. If you asked for a preview only, the agent stops after the report.

## How chat confirmation works

Only a plain **Yes** or **No** in your next message in the same chat counts. You can ask a question or change your instructions instead. The agent will answer or revise the proposal and ask again. An earlier approval cannot apply to the revised proposal.

The agent identifies the sender and relays the answer. Use a trusted agent because the local helper cannot independently authenticate chat messages. The helper checks the project and proposal against the exact preview you saw. If either changed, it requires another preview.

Chimera keeps one pending preview per project under `~/.agents/chimera/previews/`. This file contains a single-use ID, a fingerprint and the type of operation. It contains no chat text. Either answer consumes the preview. A newer preview replaces it.

## What changes

<picture>
  <source media="(max-width: 600px)" srcset="migration-mobile.svg">
  <img src="migration.svg" alt="The migration preview separates files to keep, active rules to record, open work to propose and old workflow files to archive. Reply No to cancel or Yes to apply this preview.">
</picture>

Chimera installs the local checker, the ordinary project skill, agent instructions, a project brief and `chimera.yml`. It creates native records for current decisions, requirements and unfinished work. New task records start as proposals. Existing proof remains historical evidence. It cannot grant a new approval.

The agent keeps application code, tests, useful documentation and current project instructions in place. The helper removes only selected obsolete files or exact text blocks. It saves the original files and their permissions in **`old sdlc/`** at the project root. The folder contains an index and a ZIP so retired instructions do not remain active. Keep this folder private and backed up. Git ignores it. A new clone will not have the rollback copy.

After migration the agent runs `doctor`, checks the approved commands and compares the transferred requirements with their sources. Only approve commands you trust. They run with your local privileges. The checker validates structure and recognized ledger fields. It cannot prove that the agent understood every business rule or found work stored outside the project.

## Roll back

Before starting new work, enter **`/chimera-migrate rollback`**. Review the files to restore or remove. Reply **Yes** to the rollback question in the same chat or **No** to cancel. Rollback restores original content and file permissions and removes the migration archive. It preserves unrelated files. It stops if the archive is damaged, an affected file changed or later work needs protection.

If a process stops during installation, first make sure it has exited. Use [interrupted installation recovery](upgrade22.md#preserve-custom-work) from a trusted complete package. That restores the previous state of the interrupted operation. Run a fresh preview afterward.

## Install and update

If you used 2.9.0, update the shared skills to get chat confirmation. With the dependencies installed, run this from the extracted [full 2.9.1 package](getting-started.md#prepare-the-package).

```sh
python3 tools/chimera.py update --install
```

Start a new chat after installation. The shared installation puts both skills under `~/.agents/skills/`. If the Claude skills folder exists, it also installs a manual entry there. The skill-only ZIP contains the ordinary skill and checker. The migration helper stays outside your project.

A fresh shared installation defaults to **automatic compatible updates**. Existing settings and project pins remain in effect. Eligible updates run before new recorded work. A major upgrade, pending work or a protected workflow still requires review or delay. Automatic updates never start migration. To receive notices instead, run `python3 tools/chimera.py update --mode notify` from the package. See [update policy](upgrade22.md#choose-an-update-policy) and [2.9 validation](validation29.md).

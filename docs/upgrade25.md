# Chimera 2.5

The Lead can submit a request and its tasks once, try the design early and check a small part of the work. The project keeps the task records, business rules and final verification history. This version includes the status and handoff improvements planned for 2.4.2.

## Upgrade a project

Finish pending work and back up the project, including `.chimera/local/`. Use an external copy of the 2.5.0 package. Run these commands from the project you want to upgrade.

```sh
PACKAGE="/path/to/chimera"
python3 "$PACKAGE/tools/chimera.py" --version
python3 "$PACKAGE/tools/chimera.py" --root . init --upgrade --dry-run
```

Read the preview before applying it. The installer preserves project settings and knowledge records. Resolve any invalid records. Check the following fields if your project uses custom metadata.

- On tasks, rules, policies and decisions, `chimera_actions` and `chimera_resources` select governing records. These new fields take nonempty lists of exact names. Leave existing custom fields named `actions` or `resources` as they are. They do not affect routing or verification.
- On open tasks, put skill routes in a list such as `skills: [build/migrate]`. Omit the field for no routes. A blank field still means no routes.
- Closed tasks can keep historical values in these fields. The upgrade does not rewrite the history or grant fresh acceptance.

```sh
python3 "$PACKAGE/tools/chimera.py" --root . init --upgrade
python3 .chimera/chimera.py --version
python3 .chimera/chimera.py doctor
```

Start a fresh session to load the updated project skill. Existing projects keep their review settings, check order and [parallel check configuration](upgrade241.md). The protected GitHub workflow keeps its existing verification commands.

## Submit once

For **new local tasks**, the Lead supplies the full request, outcomes, paths, acceptance sources and checks. The following example assumes the project already defines `F-TITLES` and the `titles` check. Use `--start` only when the user has authorized the work.

```sh
python3 .chimera/chimera.py plan feature --submit --start <<'PLAN'
request: |
  List public song titles in playlist order, including repeats.
tasks:
  - outcome: Show every public title in order with duplicates
    owns: [src/titles.py]
    source: [F-TITLES]
    check: titles
PLAN
```

Chimera generates ordinary Markdown tasks. The usual planner checks them before saving. For a single task with one criterion and one request line, it assigns line 1. For several requirements, map the lines explicitly. Use `request: |` to preserve line breaks. Quote text that contains a space followed by `#`. YAML comments and folded multiline requests can conceal requirements and are rejected.

If independent review is required, the plan waits for a fresh Verifier. Otherwise `--start` starts tasks without prerequisites in the new batch, subject to normal checks. If start fails after the plan is saved, fix the blocker and run the suggested `start` command with the existing IDs. Before editing, compare the displayed records and contracts with the request.

Keep using `plan ROUTE TASK-ID ...` for existing tasks. You can also use `--start` with these IDs. For multiple outcomes, use `product` and a combined check. See [submissions and dependencies](../.agents/skills/chimera/references/cli.md#submit-tasks). The Lead still owns product decisions, documentation and any amendments that the user authorizes.

## Match a rule across folders

A task and a governing record can both declare `chimera_resources: [playlist-export]`. The rule follows that resource even when the file path changes. The same applies to `chimera_actions: [publish]`. Either match adds the rule. Names are case-sensitive. Chimera does not guess names from prose. Existing links, scope and path matches still apply.

```sh
python3 .chimera/chimera.py impact --action publish --resource playlist-export
```

Use paths or global scope when a rule must also apply to a direct edit. A direct edit has no task declarations.

## Test while building

For an uncertain interaction or layout, try a small working version within the agreed scope. Inspect what a user would see. Use `check TASK-001` on a started local task for early feedback. It runs automated criteria and applicable sensitivity checks. Naming every task in the plan also runs the integration check. Other project-wide checks and manual observations wait for `finish`.

A preview is **provisional**. It cannot accept work, replace a review or confirm a physical trial. It still executes real project commands with local permissions. Run only trusted commands. Skip the preview when you are ready for final verification. Use `finish` with all task IDs on the final files.

## Resume with less reading

Use `status TASK-001 --handoff` for a known request. For the full board, `status` can reuse unchanged reads during that one command. It keeps no verdict cache across commands. Rerun status after concurrent edits. The board does not lock the working tree.

For independent Engineers in a rolling wave, unrelated tasks can appear as an ID and title. The assigned task and its governing records remain in full. Shared successful checks can print once during a combined finish. Each task still retains its results.

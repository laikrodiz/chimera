# Operating Chimera 3.7

[Quick start and workflow](../README.md) · [Verification results](validation37.md)

## Choose independent review

Set `independent_review` in the project policy before a request. If `independent_review` is missing, it defaults to `auto`, including on upgrades. The engine reads the policy in `brief`. It includes the policy file in the project snapshot. Changing it during work invalidates the evidence.

In `auto`, routine local work uses checks and self-inspection. A feature requires a written plan. A risk, incident, release, critical policy or multi-task plan adds independent plan and result review. Use `on` to require both reviews for every change. Use `off` for checks and self-inspection even for a product. Required plans and task checks still apply.

An explicit `"independent_review":"on"` in `start` or `amend` raises the requirement for that job. Only the project owner should change the local policy. A host envelope retains its own review rules and audit selection, including under `off`. A request file by itself only binds the original message.

When independent review is required, the Lead starts a fresh subagent from the `verifier` assignment in the response. Use `title` for display names (`Verifier Plan`, `Verifier Result`) or `name` for native task names (`verifier_plan`, `verifier_result`). Append a number if a name is taken. Give each Verifier the original task, project root and `review --inspect` command. The reviewer supplies its own findings. Keep the actual host identity for `by` and `witness`. Display names do not authenticate the reviewer. Required reviews remain pending if the host cannot provide a separate reviewer.

## Parallel worktrees

In `chimera.yml`, `parallelism` defaults to `off`, including when an older policy omits the key. Upgrades keep explicit settings. A 3.6 project with `auto` keeps `auto`. To allow Engineers, set `parallelism` to `auto` or `on` before starting work. This does not change `independent_review`. Honor a user's explicit preference by supplying `parallelism` in `start` or `amend`. The project setting `off` blocks parallel work even if a request asks for it.

- `auto` favors sequential work. Use a wave only when the time saved by overlapping work clearly exceeds setup, coordination, integration and likely rework. Consider the remaining work after each step or integration. The number of modules alone cannot establish a benefit.
- `off` disables the `wave` command. The Lead uses sequential steps.
- `on` directs the Lead to dispatch all ready tasks that can run together. Use sequential execution only if workers are unavailable or parallel work is unsafe.

For `auto` and `on`, the Lead can see `after_approval` in a plan that will unlock multiple tasks. This preview does not authorize edits. In BUILD, if at least two tasks are ready, use `wave` before editing or supply the actual reason for a sequential step. For example, use `step ID --serial-reason "No available worker slots"` if the host has no free slots. The engine rejects an empty reason and records the reason in the step evidence. The result Verifier sees `serial_reasons` when review applies. Chimera cannot determine whether a reason is true. A single ready task can proceed directly.

In a local Git project with a commit, give each task a unique ID and literal file paths. Use `after` for all prerequisites, including earlier owners of the same files. Settle shared interfaces and allocate separate ports and other shared resources. The engine cannot infer semantic dependencies. Keep one Lead in the original project.

Run these commands from that project with `python3 .chimera/chimera.py`.

| Command | Effect |
| --- | --- |
| `status` | Shows completed IDs, ready IDs and outstanding worker paths. |
| `wave [ID ...]` | In BUILD, reserve a subset or all currently ready tasks. Returns one assignment and working directory per task. |
| `integrate ID` | After the Engineer stops, validate its changes, test the combined candidate and record a passing step. |
| `release ID` | Withdraw an assignment and leave its worktree intact. The old worktree cannot submit results. |
| `step ID` | Resume ordinary sequential work with no active assignments. |

The Lead dispatches Engineers through the host. A worktree contains the measured project inputs at dispatch, including earlier accepted changes that have no commit. Ignored dependencies may be missing. Each Engineer must use only its assigned directory and files. Chimera uses a separate bare Git repository under `.chimera/local/engineers.git` for the worker registry. It reads existing commit objects from the project's object directory. The project's Git metadata can remain read-only. Keep that object directory in place during the run. Engineers share the worker registry and local permissions. They do not isolate untrusted processes. A host enforcing permissions must restrict Engineer writes itself. Keep the main project unchanged until integration. Do not stage, commit, switch branches or change the workflow inside a worker.

The journal serializes integration. Chimera compares a worker against its own starting files, then checks the result with the latest accepted files. A conflict, rejected test or changed main project blocks acceptance. Correct the worker and retry. Stop workers before releasing them. Release all outstanding assignments before amending the plan, reopening a task or resuming sequential work. Cancellation invalidates results but preserves worktrees. Inspect retained directories with `git --git-dir=.chimera/local/engineers.git worktree list`. Save any needed files before removing a worktree. A process interruption can leave files on disk. Compare them with the last checkpoint before resuming.

Successful integration normally retires the detached worktree. Extra ignored files or later changes cause Chimera to report the retained path. No stage, commit, branch merge or publication is required. If Git worktrees are unavailable, use sequential steps. Final project, task and integration checks still apply.

## Configure a trusted host

Use this only where the launcher can protect the installer, project policy, runtime, manifest, state and host inputs from changes by the agent. The launcher must check the complete user request, including exclusions and preserved behavior. It must mediate writes and provide the same files to every participant. Never let a model generate its own authority. Without this isolation use the ordinary installation.

1. Choose a stable absolute path for the host contract outside the project. During initial installation add `--host-contract /absolute/host/contract.json`. To enable it on an existing project, finish open work first and include `init --upgrade --host-contract /absolute/host/contract.json`. The path is stored in the install manifest. Subsequent upgrades preserve it. A different path cannot silently replace it.
2. Before starting a request, set `CHIMERA_REQUEST_FILE` to an external file containing the complete original bytes and `CHIMERA_CONTRACT_FILE` to the pinned path. From the project root, run `python3 .chimera/chimera.py prepare` with the host scope on standard input. Save its JSON output to the pinned file before launching the agent. Use a temporary file and atomic rename. Never hand off a failed preparation. This command does not approve any work.
3. The host scope is an object such as `{"work":["feature"],"impact":"bounded","scope":["src/new.py","tests/test_new.py"]}`. List all applicable work types and risks in work. List the exact allowed paths in scope. Use controlled or uncertain impact for ambiguous changes, public contracts, stored data or unresolved dependencies. Include `"audit":true` for full review. The engine binds the request digest and the starting snapshot. The host must prevent alternate write paths. If a scope correction is needed, restore the original inputs, issue the corrected original and envelope, and amend with the new message. For an incompatible replacement of the task, cancel and start again.
4. The lead runs `brief --inspect` and uses host_scope as owns. A host-bound job fails closed if the contract or request changes. Use `evidence` to see verification.skipped for actual omissions and shadow for audited decisions. AUTO_VERIFIED means the engine proved the exact change. VERIFIED means independent approval. Both require a successful current `finish`. Neither authorizes publication.

### Example host input

This is an example of a complete original request for a literal replacement. Preserve the actual UTF-8 bytes and line endings when you write the request file.

```json
{"operation":"replace-text","path":"notice.txt","before":"Draft\n","after":"Approved\n"}
```

The launcher prepares the envelope before starting the agent. The launcher owns the external directory and controls the paths. The example assumes you installed the project with the contract path shown here.

```sh
export CHIMERA_REQUEST_FILE=/absolute/host/request.json
export CHIMERA_CONTRACT_FILE=/absolute/host/contract.json
python3 .chimera/chimera.py prepare > "$CHIMERA_CONTRACT_FILE.tmp" <<'JSON' && mv "$CHIMERA_CONTRACT_FILE.tmp" "$CHIMERA_CONTRACT_FILE"
{"work":["document"],"impact":"bounded","scope":["notice.txt"]}
JSON
```

Check the exit status before launching the agent. For an executable example, see the [temporary project demo](../evals/demo34.py). The demo exercises the protocol in one process. A production launcher must independently enforce the permissions.

### Eligibility

For V1 the original message itself must be exactly one JSON object with operation equal to replace-text, a literal path, and complete before and after text. Only a single nonexecutable, non-test .txt file is eligible. A mismatch blocks the check. A failed check also revokes automatic acceptance on retry. Free prose, model-generated equals rules, secondary obligations, policies and any risks exclude V1.

For V2 plan omission, only one bounded feature with new source and new test files is eligible. Every path needs a configured covering command. All scoped files must be present in the final changes without executable mode. Editing existing code, changing existing tests, mixed work, amendments, declared tasks or governing records retain plan review. The host must identify product work and hidden risks. The engine cannot reliably classify every natural language request. A single ordinary bug or document already required only a result reviewer in 3.3.

Earlier three-field host envelopes on unpinned installations remain in shadow mode. The primary route and additional work in `also` accumulate. A privacy repair must include bug as work to run the restoration check. An unexpected risk at step or check stops work. Restore the unauthorized edits and amend with a plan. Project policy and measured evidence remain mandatory. Qualitative controls still need reviewer judgment.

## Product work

Keep one parent request in each working directory. Break a product into at least two capabilities before editing. A task records a feature, an exact source quote, a measurable outcome, assigned files, dependencies and a check. A feature can have several tasks. Use one task list for other work with independently useful parts. A single ordinary repair does not need a task list. See the [schema and commands](../.agents/skills/chimera/references/tasks.md).

1. The engine requires an ordered list and a separate integration check. Dependencies must point to earlier tasks. Shared files require an explicit dependency. Task paths can add risk controls before plan approval. If PLAN applies, one reviewer checks the whole plan.
2. By default the Lead implements one task at a time. If Engineers are enabled, follow [parallel worktrees](#parallel-worktrees). Use `permit PATH` for pre-write checks. Use `step ID` to validate changed files and run that task's check. A failed step stays active. View the last failed report with `evidence`. The journal keeps earlier attempts.
3. After the last step, `check` checks the combined tree. It runs each task check on those files and runs the integration check. It reuses the result of a project check already run on the identical tree in this pass. It rejects duplicate commands or identical assertion files. If REVIEW applies, a fresh reviewer must cover every task and the combined outcome.
4. To revise a completed task, restore unrecorded edits and run `reopen ID` before making the change. Earlier files stay on disk. This clears progress from that task forward. A changed plan requires an amendment, new task checks and any required plan approval.

Set `CHIMERA_REQUIRE_TASKS=1` in a trusted launcher to require structured work even if the lead selects another implementation route. Read-only work stays read-only. Without this setting a lead can misclassify a large job. The engine checks recorded structure. It cannot infer all intended capabilities, identify every superficial test, or guarantee that a quote represents the intended behavior. Reviewers must check these points. Only trusted tests may run. Named checks use their project configuration. Python assertion files run with host permissions in temporary copies, without Git history.

## Efficient operation

- Use `brief --inspect` once for a small, trusted project. It includes the installed instructions, project notes, check names, coverage, paths, and Git status when available. It displays up to 12,000 bytes of source text. It omits files over 6,000 bytes. With more than 12 project files it lists up to 60 names and skips source previews. Inspect omitted paths and dependencies as needed.
- Use `review --inspect` to see the review packet and relevant files. At plan review this includes scoped inputs. At result review this includes changed files and differences against the saved original. The same file and byte limits apply. The engine omits source previews for the secrets route or a declared secrets risk. File filters cannot guarantee redaction. For sensitive projects use plain `brief` and `review`. Even these can contain sensitive instructions, paths, messages and test output.
- Use `--short` with start and amend to retain the complete contract and omit reference names. Include the plan in the request for plan review. If the plan is missing or blank, Chimera refuses to begin that review. It checks declared and inferred risks.
- After check, decide and finish, `--short` returns the status and next action with less repetition. Use `status` for context after an interruption. Use `evidence` to inspect saved results. Reviewers must check missing information independently. The short response does not approve any work.

## Review model

- Read-only work needs no record. `status` on a fresh project returns IDLE.
- `start` captures the original message, scope and baseline. Work type, project rules and risks determine the required evidence. Additional requirements point to exact source text. The complete message always remains an obligation.
- PLAN requires an independent decision before edits. Otherwise work enters BUILD immediately. The lead makes the authorized changes. The single active request can cover multiple files.
- `check` runs deterministic rules and project checks. For a bug it restores affected original files one at a time in temporary projects. Inspect the failure reason. A command that exits with code 1 for an unrelated error can also produce a red result.
- CHECKED means checks passed. The agent must inspect the result and disclose that no reviewer approved it. REVIEW requires a fresh decision. The reviewer can repeat a qualifying regression suite or run independent Python assertions in a copy. For reviewed high-risk software, require independent assertions and a reviewer distinct from the plan reviewer.
- CLARIFY pauses a review when the requested scope is ambiguous. Use verdict `clarify` with a question in findings before testing a speculative requirement. Ask the user, then amend with their new message. Restore the original baseline first if the answer expands reviewed work. The engine rejects a plan-only amendment or a repeated message. Without a trusted original it cannot authenticate the answer.
- `finish` requires current checks, exact proof or independent approval as selected. A reviewer can reject a result or mark missing evidence as unknown. A changed artifact needs fresh evidence. `challenge` permits one separate review of an incorrect measurement. It cannot reverse an inspection.
- `amend` records corrections, additional scope and risks. It retains earlier obligations and invalidates prior decisions. Changes can require a new plan. For unrelated work use a separate project directory or complete the active work first.

Read [commands](../.agents/skills/chimera/references/cli.md) and [engineering principles](../.agents/skills/chimera/references/principles.md).

## Host integration and limits

A host can supply `CHIMERA_REQUEST_FILE` for the verbatim task, `CHIMERA_INTENT` for read-only authority and `CHIMERA_ACTOR` for the current identity. Use distinct actors for the lead and reviewers. With identity binding enabled, use the same actor value for the reviewer name. For every intended write the host can call `permit PATH` before allowing the edit. An error denies that action. The host must enforce the response, prevent alternate write paths and control these inputs. The package does not install host hooks or prevent arbitrary shell writes. There is no publication command.

Checks and reviewer code run with local permissions. Temporary copies isolate ordinary files, not malicious code. Use trusted commands and an external sandbox for untrusted projects. The state database contains original messages, scoped file contents and evidence. Keep it private. The event chain helps detect accidental edits. It cannot authenticate users or resist a local administrator. The snapshot covers project files visible through Git or the local file walker, configured environment files and workflow inputs. Ignored files, transient changes, external services and physical state require separate proof. Symbolic inputs can block verification. An empty evidence field blocks acceptance. The engine cannot judge the truth of a written observation.

## Upgrading

### From the public 1.4 release

We tested a fresh 1.4 software project from [the previous main branch](https://github.com/laikrodiz/chimera/tree/be6b9879ce3e91770fd4de02d6905c109b54adcd). The 3.4 installer stopped with a locally modified runtime error. It cannot recognize all the older files. Do not force the upgrade or discard the old project.

1. Complete outstanding reviews with the existing version. Keep a backup of the entire project, including local history.
2. If you rely on the protected GitHub workflow, task commands or worktree manager, keep that installation. This release covers local execution only.
3. For a local migration, initialize 3.7 in a separate empty project. Copy your deliverables and tests into it. Keep the new runtime and skill. Merge your own project instructions, policy, and checks by hand, omitting obsolete workflow instructions.
4. Review the project records and exclusions. Run `doctor`, the project test command, and a representative task in the new project. Compare the results before switching. Keep historical approvals in the old copy.

### From 2.x and 3.x local projects

Finish or cancel open work in the existing runtime. Back up the project. Test the installer on a separate copy first.

```sh
python3 tools/chimera.py --root /path/to/copy init --upgrade
cd /path/to/copy
python3 .chimera/chimera.py doctor
```

Inspect the changes. The installer refuses protected GitHub projects, custom skill locations, unrecognized managed files, and unfinished work. It retains project policy and local history. A runtime change invalidates prior verification for the current snapshot. Earlier verdicts remain historical. The 3.4 release tests covered upgrades from 3.3 across all five project types.

Update integrations to use a written plan for features, risks and multiple tasks. Use ordered tasks and a separate integration check for a product. Keep one active request per working directory.

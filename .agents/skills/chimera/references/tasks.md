# Products and multi-part work

Use product for an entire product. Keep the primary route for a narrower change. A product needs at least two distinct capabilities. For a request with several independently useful results, include tasks even on other routes. Keep a single repair or one cohesive change small.

Use a separate check for each task plus one more for integration. Start once. Add these fields to the normal request, scope, risks and plan.

```json
{
  "tasks": [
    {"id":"a","feature":"Entry","quote":"enter items","expect":"Accept a valid entry","after":[],"owns":["src/entry.py","tests/entry_case.py"],"check":"tests/entry_case.py"},
    {"id":"b","feature":"Display","quote":"view items","expect":"Show saved items in order","after":["a"],"owns":["src/display.py","tests/display_case.py","tests/together.py"],"check":"tests/display_case.py"}
  ],
  "integration":{"expect":"An entered item appears in the display","check":"tests/together.py"}
}
```

- Cover every user capability. Use a short exact quote from the request for each task. Map each additional requirement by the same quote or add e.g. `"covers":["R2","R3"]` to a task or integration. The first message is R1. Its explicit requirements start at R2 in input order. See status for IDs after amendments. Keep all requirements on retry. Preserve all conditions, exclusions and corrections. Check the full request even when independent review is off.
- The lead owns the tasks. Use unique simple IDs. List tasks in execution order. In after list only real earlier prerequisites. An integration check runs at the end and alone creates no dependency. Use literal paths within the top-level owns patterns. Shared paths need a dependency. Include the integration assertion file in the last task.
- Use a different configured project check name or a different trusted Python file under tests/ for each check. Do not duplicate a command or copy a test under a second name. For a Python file write top-level assertions that execute on actual results. The engine runs the file as a script in a copy without Git metadata. Import from the project root. A test definition alone will not run. Let the script finish normally. An early exit prevents evidence collection. Use the project's normal tests too. Do not run untrusted code.
- For PLAN get independent approval before edits. For sequential BUILD edit only the first unfinished task’s files when no Engineers are active. Run `python3 .chimera/chimera.py step ID`. Fix a failing task before continuing. Follow the returned next action. Use status to resume.
- After all steps run check --short. It checks every part on the final files, including one real combined scenario. If a repair needs a completed task, restore unrecorded edits first, then use reopen ID before editing. Repeat that step and every later step. To revise scope or tasks use amend with a reason and the revised list. Wait for BUILD.
- For REVIEW assign one fresh Verifier Result to inspect the complete product, all tasks and integration. The reviewer must test software independently. For CHECKED inspect the integrated product yourself and run finish. Never report a successful step as final acceptance.

## Waves

Use the project's `parallelism` from `brief`. For an explicit user preference, set `parallelism` in start or amend. A project set to off blocks waves. Respect host restrictions. No separate user request for parallel work is needed.

- `auto`: Prefer sequential steps. Use a wave only if independent, substantial work with settled interfaces will clearly finish sooner after startup, coordination, integration and likely rework. Compare the work that can overlap with those costs. Several files, modules or tests alone are insufficient. If uncertain, build sequentially. With multiple ready tasks use `step ID --serial-reason "short reason"`. A result Verifier checks the reasons when review applies.
- `off` (default): Use sequential steps. Independent Verifiers still run when required.
- `on`: Launch all ready Engineers that can run together within available slots. Use the Lead for a single task with no concurrent work. If parallel work is unavailable or unsafe, use `step ID --serial-reason "reason"` when several tasks are ready.

Parallel execution does not change review requirements. Before starting, agree on shared interfaces and list all dependencies in `after`. Give each Engineer separate files. The last listed task owns the combined test. It can write that test before the other modules exist. Only the engine runs it after all tasks pass. Do not add dependencies for the combined test alone.

1. In BUILD run `python3 .chimera/chimera.py wave` for all ready tasks, or `wave a b` for the available slots. Requires Git, a commit and permission to create local worktrees. Chimera uses its own registry under .chimera/local. The project's .git can be read-only. Never copy Git metadata or override Git paths. If unavailable, use sequential steps.
2. Launch one implementation worker per returned assignment concurrently with the host's agent tool. Use a worker with write access named `Engineer <task ID>`. Support and review roles cannot implement. Pass the complete assignment including root and instructions, original requirements and interface constraints. Require edits only in that worktree and its owned files. No staging, commits, workflow commands or reviews. Do not edit the main project while workers are assigned.
3. When each Engineer stops, run `python3 .chimera/chimera.py integrate ID` from the main project. This tests that change with the latest accepted files and records the step. On failure correct the worktree and retry. Use `status` to resume. Reassess newly ready work. In on, dispatch it with `wave ID` as slots open. In auto, add an Engineer only if the remaining overlap still pays for coordination. Wait for active Engineers to finish before sequential work.
4. Stop a worker before `release ID`. This revokes the assignment and preserves its worktree for inspection. Release outstanding workers before changing the plan, reopening or switching to sequential work. Cancellation revokes all assignments. Never discard unknown edits.
5. After integration of all assignments, finish any remaining steps and run the usual combined check and required reviews. Only the Lead uses the main workflow. The engine does not launch agents itself.

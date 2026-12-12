# Products and multi-part work

Use product for an entire product. Keep the primary route for a narrower change. A product needs at least two distinct capabilities. For a request with several independently useful results, include tasks even on other routes. Keep a single repair or one cohesive change small.

Start once. Add these fields to the normal request, scope, risks and plan.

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
- The lead owns the tasks. Use unique simple IDs. List tasks in execution order. In after list only earlier prerequisites. Use literal paths within the top-level owns patterns. Shared paths need a dependency. Include the integration assertion file in the last task.
- Use a different configured project check name or a different trusted Python file under tests/ for each check. Do not duplicate a command or copy a test under a second name. For a Python file write top-level assertions that execute on actual results. The engine runs the file as a script in a copy without Git metadata. Import from the project root. A test definition alone will not run. Let the script finish normally. An early exit prevents evidence collection. Use the project's normal tests too. Do not run untrusted code.
- For PLAN get independent approval before edits. In BUILD edit only the active task's files. Run `python3 .chimera/chimera.py step ID`. Fix a failing task before continuing. Follow the returned next action. Use status to resume.
- After all steps run check --short. It checks every part on the final files, including one real combined scenario. If a repair needs a completed task, restore unrecorded edits first, then use reopen ID before editing. Repeat that step and every later step. To revise scope or tasks use amend with a reason and the revised list. Wait for BUILD.
- For REVIEW assign one fresh result reviewer to inspect the complete product, all tasks and integration. The reviewer must test software independently. For CHECKED inspect the integrated product yourself and run finish. Never report a successful step as final acceptance.

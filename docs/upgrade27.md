# Compact guidance and independent reviews

These changes were tested in the 2.7 candidate and first shipped in [Chimera 2.8](upgrade28.md).

The agent reads a short project entry point and opens the guides for the current work. New or changed behavior still requires a plan. The Lead maps each original requirement to a check, preserves business rules and separates independently useful outcomes. For a small, reversible edit with existing coverage, run `finish` in the project and retain its evidence.

## When review is required

A fresh plan Verifier asks which wrong result could pass the proposed checks. Each task must work with only its prerequisites. A different result Verifier predicts adverse cases from the request and its contracts before inspecting the implementation. The reviewer checks affected callers, tests and documentation. A software approval still requires independent assertions that run on the reviewed revision.

Existing project checks provide evidence about that revision. Repeat a check when a requirement calls for it or its evidence is in doubt. After result approval the Lead must still run `finish` with all task IDs. Only `REQUEST VERIFIED` accepts a planned request. An individual task can pass while a review or other work is pending.

## What appears in the terminal

Engineer briefs retain the complete contract. The checker groups successful criteria and shared checks. It can shorten a repeated result when the evidence and governing file notices are unchanged. Each task keeps its full `finish.json` under `.chimera/local/work/`. Failures, unstable checks, missing evidence and new notices still require attention.

If you parse terminal messages, use the saved evidence for each task and check the whole request verdict. A successful individual check never grants permission to publish or deploy.

## Upgrade

Use the [upgrade procedure](getting-started.md#upgrade-an-existing-project) with the 2.8 package. Finish active work first. Preview before applying the upgrade. Preserve project settings and custom startup instructions. Check the version and run `doctor`. Open a new session to load the updated project skill.

No new project settings, hooks, service or approval roles are required. The protected GitHub checks are unchanged.

## Measure workflow text

Run `python3 evals/workflow_cost.py` from the source directory with PyYAML and tiktoken installed. The five-task fixture includes both reviewer packets and decision responses. Its total measures command output. It excludes model reasoning, input files, other tool calls, host instructions and user messages. Use this same meter for older versions to compare equivalent work.

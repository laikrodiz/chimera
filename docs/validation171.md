# Chimera 1.7.1 efficiency checks

A local script installed all three ZIPs in temporary Git projects. Each used the same Python function, one command test, and the same final change. The script ran three workflows seven times for each version, in randomized order. It included interpreter startup, checks and all required local commands. Installation, task file authoring, coding time and model calls were excluded. Reviewers were simulated in the disposable test projects. The reviewed case required two decisions and an executable test.

| Version | Startup tokens | Covered fix | Feature | Feature with two reviews |
| --- | ---: | ---: | ---: | ---: |
| 1.7.1 | 1,670 | 0.252 s | 0.492 s | 1.502 s |
| 1.7 | 3,949 | 0.252 s | 0.497 s | 1.534 s |
| 3.9 | 1,405 | 0.501 s | 0.502 s | 1.124 s |

Times are medians. Small differences can be noise. Startup text uses the o200k_base tokenizer. For 1.7 and 1.7.1 the count includes the installed project instructions, skill and project notes. For 3.9 it includes the project instructions and the output of the initial inspection command, which already includes its skill and project notes. Actual projects and existing custom instructions can differ.

The original 1.7.1 draft used 1,599 startup tokens. Restoring engineering rules and explicit reading instructions added 71. The command timings above predate this text change. The engine is unchanged.

The startup count excludes later reading. The common routes section adds about 351 tokens. Reading the entire routing file adds 1,100 instead. For comparison, 1.7 includes that guidance at startup. Both versions also require task planning guidance for recorded work.

## Reviewer reading

On the reviewed feature the original plan and result responses together used 524 tokens. The new responses used 861. They included the task, governing feature, check definitions and current evidence summary. Reading the old responses, the task context and relevant check definitions for each reviewer, plus the final evidence file for the result reviewer, used 1,365 tokens. This example therefore saved 504 tokens across two reviews. If a reviewer needs every log or already has the information, the saving can be smaller or disappear. Both versions still require inspecting the actual work.

## Restored startup instructions

Two new tests failed on the shortened guide. They check for the engineering rules in the installed startup text and for routing instructions before task creation. The revised package passed 192 unit tests and 48 adversarial tests. An upgrade from 1.7 and a repeat installation preserved project instructions, configuration and saved records for software, documents, research, processes and general projects.

## Matched Sol 6.2 exercises

Each exercise used separate fresh projects on 1.7.0 and revised 1.7.1. Both runs received the same request and role with different project directories. Sol 6.2 used medium reasoning effort. Agents received no expected answer. Each could work only in its assigned project. The coordinator checked saved records, command history and outputs.

- **Two outcomes in one file.** Both Leads created separate parsing and formatting tasks, ordered access to their shared file, selected both product and privacy routes and defined a combined check. Both stopped before editing the source. This exercise ends at the plan review handoff. It does not test the proposed checks against an implementation.
- **Interval repair.** Both Leads used one bug task. Both retained the full request, added regression tests and obtained a verified result. Restoring the original implementation broke three tests in each project. A separate check compared both repairs with a set of covered minutes for every ordered list of up to four intervals with endpoints from −2 through 2. Each passed all 54,241 cases and preserved the input.
- **Independent review.** Each Verifier received a result that passed its project sample. The coordinator scripted the prior plan approval for this fixture. Both Verifiers ran independent assertions and recorded a rejection. Each found that deleting a team at a zero balance loses required entries and changes the order if a later entry restores that team.

In both revised Lead sessions, the command history shows a read of the routing file and planning guide before task creation. Both opened the whole routing file. One opened the planning guide twice. The startup rules guide behavior. The engine cannot check which paragraphs a model understood.

## Limits

The timing and token figures measure local commands and selected text only. They do not measure end-to-end model time, billing, precision or the benefit of parallel work. The Sol exercises cover one run per case and version. They cannot establish equal reliability or isolate the effect of the restored instructions. Separate tests check that sequential execution retains the task and review requirements and that parallel work still respects scope and dependencies. Large items are explicitly listed for separate reading.

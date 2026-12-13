# Coordinate

## Principles
- Keep accountability with a named Lead and one owner per deliverable.
- Resolve blocking dependencies before parallelizing independent work.
- Use the smallest sufficient worker set; Lead owns root-cause diagnosis and design judgment.
- Exchange self-contained briefs, compact findings, and artifact references.
- Isolate concurrent mutation. Natural-language cooperation is insufficient for shared-state safety.

## Route
| Section | Situation |
|---|---|
| [delegate](#delegate) | Assign investigation, implementation, or review across workers. |
| [compete](#compete) | Compare independent approaches or obtain independent judgment. |
| [autonomous](#autonomous) | Work continues unattended, across sessions, or through many iterations. |

## delegate

- The Lead owns the request and all changes. Follow project settings, user instructions and host permissions.
- For required reviews spawn fresh independent subagents named `Verifier Plan` and `Verifier Result`. Use `verifier_plan` and `verifier_result` for native task names. For retries or collisions append a number. Never reuse the Lead, an Engineer or a prior Verifier. Use the user's model choice. Give each reviewer the root, original task and review command. Reviewers inspect the artifact and submit their own observations.
- Do not give reviewers the preferred conclusion. Stop on a missing reviewer or unresolved judgment. Keep the task open.
- One active request owns each working directory. Keep parallel writes disjoint and run final checks on the combined tree. For parallel implementation follow [waves](tasks.md#waves). The Lead dispatches Engineers. The engine creates detached worktrees and integrates checked files without staging, committing or publishing.

## compete

Compare alternatives against the same user requirements and input examples. Keep one selected implementation. Record the decision and unresolved trade-offs.

## autonomous

Continue within the given authority. Stop before a material scope change. On cancellation stop related jobs and preserve unrelated work. On resume read status and obtain current authority from the conversation.

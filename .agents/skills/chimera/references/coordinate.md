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

- The lead owns the request and all changes. Use support only when authorized.
- Assign a fresh reviewer for the plan if required. Assign another reviewer for the final work. Use the user's model choice. Give each reviewer the root, original task and review command. Reviewers inspect the artifact and submit their own observations.
- Do not give reviewers the preferred conclusion. Stop on a missing reviewer or unresolved judgment. Keep the task open.
- One active request owns each working directory. For authorized parallel work, keep writes disjoint and run final checks on the combined tree. The local engine does not create, merge or publish branches.

## compete

Compare alternatives against the same user requirements and input examples. Keep one selected implementation. Record the decision and unresolved trade-offs.

## autonomous

Continue within the given authority. Stop before a material scope change. On cancellation stop related jobs and preserve unrelated work. On resume read status and obtain current authority from the conversation.

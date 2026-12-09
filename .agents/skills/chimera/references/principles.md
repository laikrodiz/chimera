# Steering principles

Named handles for the engineering principles already built into Chimera's branch playbooks. Use a name to redirect work mid-task instead of writing a paragraph (for example: *"use Subtract Before You Add"* or *"apply Attack the Premise"*).

**Rule:** When a principle changes a decision on a non-trivial task, name the principle and the exact decision it changed. Never cite a principle that changed nothing.

## Scope and design

| Principle | One-line rule | Details |
|---|---|---|
| **Laziness Protocol** | Prefer deletion and the smallest change that solves the actual problem. | [build.md#refactor](build.md#refactor) |
| **Subtract Before You Add** | Remove dead code, obsolete paths, and filler before building on top of them. | [build.md#refactor](build.md#refactor) |
| **Foundational Thinking** | Choose the core data structures and ownership before writing logic. | [design.md#contracts](design.md#contracts) |
| **Redesign from First Principles** | When a new requirement breaks old foundations, design the coherent target state first, then migrate in reversible steps. | [design.md#explore](design.md#explore) |
| **Attack the Premise** | After repeated failed fixes on the same issue, write down the shared assumption and test it directly before trying another fix. | [diagnose.md#root-cause](diagnose.md#root-cause) |
| **Minimize Reader Load** | Collapse indirection, redundant wrappers, and hidden state a reader must track. | [build.md#refactor](build.md#refactor) |
| **Experience First** | Optimize for the user or operator's real outcome over implementation convenience. | [product.md#experience](product.md#experience) |
| **Exhaust the Design Space** | Build two or three cheap competing prototypes when high-consequence uncertainty has no precedent. | [design.md#explore](design.md#explore) |
| **Build the Lever** | When a manual task or check repeats, write the repeatable script and wire it into `chimera.yml` (`always` or an acceptance criterion). | [build.md#automate](build.md#automate) · [verify.md#runtime](verify.md#runtime) |

## Architecture and state

| Principle | One-line rule | Details |
|---|---|---|
| **Model the Domain** | Encode repeated rules and legal states in one authoritative structure instead of scattered conditionals. | [design.md#rules](design.md#rules) |
| **Boundary Discipline** | Validate untrusted inputs at entry boundaries, then pass trusted representations internally. | [design.md#contracts](design.md#contracts) |
| **Make Operations Idempotent** | Make retries and reruns converge on the same safe end state. | [design.md#state](design.md#state) |
| **Separate Before Serializing** | Give concurrent writers isolated files, records, or branches before adding locks. | [design.md#state](design.md#state) |

## Verification and improvement

| Principle | One-line rule | Details |
|---|---|---|
| **Prove It Works** | Verify the real artifact or running workflow, not a proxy like compilation or a guess. | [verify.md#runtime](verify.md#runtime) |
| **Fix Root Causes** | Reproduce the failure and trace to the earliest invalid state before editing. | [diagnose.md#root-cause](diagnose.md#root-cause) |
| **Explain the Number** | Name what limits a measured result and rule out false improvements before reporting it. | [diagnose.md#measure](diagnose.md#measure) |
| **Encode Lessons in Structure** | Turn repeated advice or mistakes into a check, test, or structural constraint. | [improve.md#enforce](improve.md#enforce) |

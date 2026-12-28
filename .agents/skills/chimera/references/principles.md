# Steering principles
Use these names to redirect work. Explain decisions plainly.

## Scope and design
- [Proportional Effort](product.md#prioritize) — use the shortest safe path for the work that remains.
- [Laziness Protocol](build.md#refactor) — choose the smallest sufficient change.
- [Subtract Before You Add](build.md#refactor) — remove obsolete paths first.
- [Foundational Thinking](design.md#contracts) — establish data ownership first.
- [Redesign from First Principles](design.md#explore) — define the target before reversible migration.
- [Attack the Premise](diagnose.md#root-cause) — test the shared assumption behind failed fixes.
- [Minimize Reader Load](build.md#refactor) — eliminate wrappers and hidden state.
- [Experience First](product.md#experience) — prioritize actual user outcomes.
- [Exhaust the Design Space](design.md#explore) — compare cheap prototypes for consequential uncertainty.
- [Build the Lever](build.md#automate) ([proof](verify.md#runtime)) — reuse tools or automate predictable work when worthwhile.

## Architecture and state
- [Model the Domain](design.md#rules) — give rules and legal states one authoritative representation.
- [Boundary Discipline](design.md#contracts) — validate inputs at entry.
- [Make Operations Idempotent](design.md#state) — ensure retries converge safely.
- [Separate Before Serializing](design.md#state) — isolate writers before locking.

## Verification and improvement
- [Prove It Works](verify.md#runtime) — test real behavior.
- [Fix Root Causes](diagnose.md#root-cause) — trace the earliest invalid state.
- [Explain the Number](diagnose.md#measure) — identify limiting factors and false gains.
- [Encode Lessons in Structure](improve.md#enforce) — prevent repeated mistakes through constraints or checks.

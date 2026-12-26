# Steering principles
Use these names to redirect work. Explain decisions plainly.

## Scope and design
- Laziness Protocol — choose the smallest sufficient change.
- Subtract Before You Add — remove obsolete paths first.
- Foundational Thinking — establish data ownership first.
- Redesign from First Principles — define the target before reversible migration.
- Attack the Premise — test the shared assumption behind failed fixes.
- Minimize Reader Load — eliminate wrappers and hidden state.
- Experience First — prioritize actual user outcomes.
- Exhaust the Design Space — compare cheap prototypes for consequential uncertainty.
- Build the Lever — automate recurring work and checks.

## Architecture and state
- Model the Domain — give rules and legal states one authoritative representation.
- Boundary Discipline — validate inputs at entry.
- Make Operations Idempotent — ensure retries converge safely.
- Separate Before Serializing — isolate writers before locking.

## Verification and improvement
- Prove It Works — test real behavior.
- Fix Root Causes — trace the earliest invalid state.
- Explain the Number — identify limiting factors and false gains.
- Encode Lessons in Structure — prevent repeated mistakes through constraints or checks.

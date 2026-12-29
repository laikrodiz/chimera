# Design

## Principles
Start from user outcomes. Check shared invariants across boundaries.

## Route
| Section | Situation |
|---|---|
| [rules](#rules) | Policies, eligibility, calculations, permissions, or exceptions. |
| [processes](#processes) | Work spans people, agents, software, or external organizations. |
| [contracts](#contracts) | Data models, boundaries, APIs, responsibilities, or replacements. |
| [state](#state) | Persistence, concurrency, retries, asynchronous work, or recovery. |
| [explore](#explore) | Important architectural or experience choices remain uncertain. |

## rules
Name authority, dates, scope, units, rounding, precedence and exceptions. Separate facts, policy and judgment. Derive boundary and negative cases independently. Resolve conflicts with owners. Make invalid combinations hard to represent. Keep one authoritative rule. Check effects on historical transactions.

## processes
Trace each handoff to an accountable person and signal. Specify capacity, deadlines, escalation, overrides, validation of uncertain choices, cancellation and recovery. For uncertain model outputs bound inputs, validate consequences and set a confidence threshold, fallback and accountable human. Pilot the complete workflow, including failed providers and human handoffs.

## contracts
Trace one real user action from input to visible result. Where can two components disagree? Give each fact one owner. For substantial decisions sketch two distinct shapes. Compare them against the same change and failure. Prefer the one with fewer copies and handoffs. Try removing a step before adding a service. Derive types from authoritative schemas. Type identifiers, validate inputs, expose minimal contracts with explicit errors, effects and timing. Test transactions and failure propagation. Keep business logic independent of transport and storage. Preserve compatibility for real consumers. Avoid speculative adapters.

## state
Name the rule, owner, legal transitions and invalid events. Prefer derived values, then flags, enums, functions or tables. Justify heavier tools. Separate writers before locking. Make shared effects atomic. Deduplicate retries by business effect, including external calls. Specify duplicate identifiers, scope, expiry and recovery owner. Detect abandoned work. Bound retries, cancel, compensate and reconcile after restart.

If timing matters add sequence to proves alongside existing proof. Link source and lines. Test normal and adverse orders via a command covering affected code. Assert required and forbidden effects immediately and at the shortest failing prefix. Check persisted state. Include repeats, late replies, cancellation, races, partial failure and restart where relevant. For critical rules rerun assertions on known defects. Enumerate short traces or sample reproducibly. For unresolved distributed risks use verify/formal.

## explore
Compare two or three cheap prototypes against fixed user, correctness, simplicity and cost criteria. Record observed tradeoffs and uncertainty. Redesign broken foundations, adopt incrementally. Consider coordinate/compete.

## Completion
Check ownership, invariants, failure handling and evidence across interfaces.

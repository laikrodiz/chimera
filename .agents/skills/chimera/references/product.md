# Product

## Principles
- Identify users, operators, decision owners, and the outcome each needs.
- Connect capabilities to an explicit objective and a plausible measure of value.
- Separate established requirements, preferences, hypotheses, and implementation choices.
- Favor a coherent set of complete capabilities. Consider costs and operational burden alongside benefits.

## Route
| Section | Situation |
|---|---|
| [intent](#intent) | Request is drafty, vague, or ambiguous on why, scope, or key trade-offs; clarify, enrich, or brainstorm starting requirements before editing. |
| [business](#business) | Business model, stakeholder needs, success measures, or constraints are unclear. |
| [features](#features) | Add, remove, prioritize, or specify product behavior. |
| [experience](#experience) | Design journeys, interactions, editorial choices, or usability. |
| [prioritize](#prioritize) | Decide what to build next, maintain a roadmap, or estimate effort/timing when a decision depends on it. |

## intent

**Intent** — Turn a drafty or ambiguous request into sharp, agreed starting requirements before creating tasks or editing files.

- **Inspect first, ask second:** Read `PROJECT.md`, relevant `knowledge/` records, and the affected code or files before replying. Never ask a question the workspace already answers.
- **Gate by ambiguity (zero slowdown on clear work):**
  - **Clear and bounded:** Restate intent in 1–2 sentences and proceed immediately.
  - **Mostly clear with minor low-cost gaps:** Restate the enriched intent, state your assumptions, and proceed.
  - **Drafty, ambiguous, or `rigorous` without a spec:** Pause once before creating tasks or editing files. Skip the pause when the user explicitly says *"just build it"* / *"use your judgment"*, when executing a pre-settled `ready` task, or during an unattended run (`coordinate/autonomous`).
- **Present a scannable Intent Brief (bullet points, no walls of text):**
  - **Why & outcome:** Restate the underlying problem and what working looks like. Separate the goal (*why*) from the user's first sketch of the implementation (*how*), and note if a simpler path fits better.
  - **Enriched shape & non-goals:** Concrete behavior, key edge cases, existing rules that must stay true, and what is intentionally out of scope.
  - **Decisive forks (max 3):** Ask only questions whose answers materially change design, UX, or scope. Pair each with a **(Recommended)** default so the user can reply *"go with defaults"* or brainstorm on the interesting fork.
  - **Optional ideas (at most 1–2):** Label any extra suggestion clearly as optional. Enrich to expose hidden assumptions and edge cases, never to silently inflate scope.
- **Carry settled intent forward:** Once aligned, move straight into `build` (`lightweight`) or put the agreed outcome, non-goals, and acceptance criteria directly into the task record (and durable `feature`, `rule`, or `decision` records when the intent outlives the task). Never leave settled requirements stranded only in chat.

### Completion

The user and agent agree on the why, boundaries, non-goals, and decisive choices, and those requirements are ready to enter the task contract or build step directly.

## business

Record who benefits, the decision and why, the measure, units, dates and exclusions. Link to the current authority. Mark unknowns and conflicting terms for resolution.

**Business** — Establish business purpose, stakeholders, economics, constraints, and measurable outcomes.

- Identify the beneficiary, user, operator, payer where relevant, and owner of consequential decisions.
- Describe the current problem, present workflow, alternatives, and evidence that the problem matters.
- Specify the intended improvement and a baseline where measurable: revenue, cost, time, quality, risk, or another relevant outcome.
- Record unavoidable constraints, available resources, dependencies, and who bears ongoing operational work.
- Distinguish a known need from a hypothesis. Test high-impact uncertainty before expensive implementation.
- Include adoption, training, handoffs, and exception handling in the economics of a proposed system.
- Define how and when business results will be measured after delivery, and who owns that follow-up. Avoid claiming business success from technical completion alone.
- Keep product direction and intentional trade-offs authoritative; route their changes through decision records.

### Completion

Create a compact business context and objective with observable success measures, relevant constraints, and clearly labeled assumptions.

## features

**Features** — Define or revise a coherent capability set and bounded feature behavior with traceable purpose.

- Group work by durable business capabilities, independent of the technology that provides them.
- Specify a feature through its actor, trigger, observable outcome, scope, exceptions, and applicable rule references.
- Check how it interacts with the complete product: conflicting behavior, duplicated capabilities, shared data, and operational load.
- Preserve explicit product choices. Avoid expanding scope from an implementation convenience or speculative future need.
- Separate current, proposed, rejected, and retired capabilities. Keep a stable identifier when refining the same behavior.
- Prioritize by demonstrated value, uncertainty, dependency, and effort; record consequential trade-offs briefly.
- Define behavioral acceptance before planning tasks. Use examples to expose ambiguous conditions and boundary cases.
- Defer implementation decomposition to plan. A button, database table, or model integration usually describes an implementation step.

### Completion

The feature has a distinct user or business purpose, coherent boundaries, authoritative rules, and a verifiable behavior specification.

## experience

**Experience** — Design user journeys, human handoffs, editorial experience, or intentional subjective product choices.

- Map the central journey from the user's starting need to its useful outcome, including human operators and downstream consumers.
- Identify confusing decisions, delays, effort, accessibility needs, and costly errors along that journey.
- Design feedback, empty states, failure recovery, transitions, and completion alongside the primary path.
- Preserve intentional visual, editorial, or interaction preferences. Record their authority and scope without turning soft preferences into universal rules.
- When experience is uncertain, try one small end-to-end prototype early within approved scope. Test in context. Compare the intended experience with what you observe before expanding. Keep the approved constraints and discard failed experiments.
- Define subjective acceptance with concrete examples or a rubric and an authorized reviewer. Automate only the properties that can be assessed meaningfully.
- Prefer fewer complete experiences. Every added control should justify its cognitive and operational cost.
- Validate the implemented experience in its actual environment, including realistic content and relevant device or human constraints.

### Completion

The main journey and its exceptions are coherent, subjective choices remain traceable, and acceptance reflects the intended experience.

## prioritize

**Prioritize and roadmap** — Choose what to build next by value, cost, risk and opportunity cost, and keep a short roadmap.

- List candidate outcomes, not features. For each: who benefits, expected value, confidence, cost, risk reduced.
- Include opportunity cost: what we cannot do if we do this.
- Score simply (value × confidence ÷ cost) to start a discussion, not to end it. The owner decides.
- Prefer work that tests the riskiest assumption cheaply, or unblocks several outcomes.
- Keep a roadmap of now / next / later. Only "now" is detailed into tasks.
- When a date, budget, or trade-off depends on effort, give ranges with confidence (for example 3–6 days, 80%) and name the biggest unknowns; run a time-boxed spike to narrow wide uncertainty, and never use estimates as acceptance criteria.
- Revisit after outcomes are measured; drop what did not pay off.

### Completion

The owner has an ordered, reasoned list (with effort ranges where a decision depends on them), and the "now" items are ready to plan.

## estimate

*(Merged into [prioritize](#prioritize).)*

## Completion

The intended value, affected people, bounded behavior, constraints, and success measures are explicit. Record consequential user choices through the knowledge branch.

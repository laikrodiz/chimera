# Product

## Principles
- Identify users, operators, decision owners, and the outcome each needs.
- Connect capabilities to an explicit objective and a plausible measure of value.
- Separate established requirements, preferences, hypotheses, and implementation choices.
- Favor a coherent set of complete capabilities. Consider costs and operational burden alongside benefits.

## Route
| Section | Situation |
|---|---|
| [business](#business) | Business model, stakeholder needs, success measures, or constraints are unclear. |
| [features](#features) | Add, remove, prioritize, or specify product behavior. |
| [experience](#experience) | Design journeys, interactions, editorial choices, or usability. |
| [prioritize](#prioritize) | Decide what to build next; maintain a roadmap. |
| [estimate](#estimate) | A decision depends on effort or timing. |

## business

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
- Prototype consequential uncertainty cheaply. Compare representative tasks and observable behavior using declared criteria.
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
- Revisit after outcomes are measured; drop what did not pay off.

### Completion

The owner has an ordered, reasoned list, and the "now" items are ready to plan.

## estimate

**Estimate under uncertainty** — Estimate effort and duration under uncertainty in a way that supports decisions.

- Estimate only when a decision depends on it (commit to a date, choose between options, budget).
- Give ranges with confidence (e.g. 3–6 days, 80%), not single numbers. Name the biggest unknowns.
- Break into recognizable pieces; compare with similar past work.
- Reduce the widest uncertainty with a time-boxed spike before committing.
- Re-estimate when evidence changes; report the change early.
- Never use estimates as acceptance criteria or as a measure of people.

### Completion

The decision-maker sees a range, its confidence, and what would narrow it.

## Completion

The intended value, affected people, bounded behavior, constraints, and success measures are explicit. Record consequential user choices through the knowledge branch.

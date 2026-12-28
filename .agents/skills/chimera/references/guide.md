# GitHub workflow

## Three layers
Keep policy, records and artifacts separate. Use the [gate](setup.md#optional-github-gate) on protected branches.

## The trust boundary
Require both gate-governance and gate-checks from integrations/github/chimera-gate.yml. Protect the workflow and policy via CODEOWNERS. Run engine and policy from protected base. Governance uses --no-checks to verify authenticated current-commit reviews without candidate code. Isolate candidate execution on a separate runner with --checks-only, no tokens, secrets or persisted credentials. Regenerate evidence. Either job alone is provisional.

## Who must approve what
Check chimera.yml. Default roles follow.
- Product owner approves business records, PROJECT.md and standard or rigorous contracts.
- maintainer approves components and processes.
- verifier approves acceptance tests, policy configuration and workflows.
- Lightweight needs checks. Standard adds one independent review. Rigorous also requires a human product owner. Manual criteria require designated roles and evidence. Critical judgment requires a human. Unknown identities and self-reviews never count.

### Working alone
init --solo LOGIN allows human authorship to fill configured roles. Agents cannot. Human standard work can pass on authorship. Agent standard work needs human approval. Rigorous still needs independent review. Avoid conflicting platform self-approval requirements.

## Any kind of project
Apply [kind-specific checks](kinds.md). Keep objective checks separate from judgment.

## Task lifecycle
Merge proposed contracts as ready before standard or rigorous work. Claim active work under own identity. Verified requires checks, sensitivity and reconciled records. Return to active for rework. Acceptance adds reviews and freezes the result. Deliver with delivery.ref. Measure outcomes later.

## Verification
Count passing attempts only. Keep all attempts. Only flaky or invalid checks can use authorized unexpired waivers. Recheck changes to intent, artifacts, environment or verification inputs.

## Limits
Check results establish only the behaviors tested. Independently assess unmapped dependencies and meaning. Local acceptance does not establish human approval. Reassess it before migration. Only protected enforcement binds acceptance to a commit.

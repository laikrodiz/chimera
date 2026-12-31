# Deliver

## Principles
Release only with permission and current evidence. Resolve documentation first.

## Route
[Integration](#integrate) · [Release and recovery](#release) · [Handover](#communicate)

## integrate
Limit changes to related work and records. Stack real dependencies only. Check local finish or the protected GitHub gate on the exact revision. Investigate failures. Never weaken policy, contracts or tests to pass. Recheck conflict resolutions. Confirm the merge completed and verify the actual merged revision. Preserve unrelated edits and evidence.

## release
1. Identify the requested version. For an approved handoff run `status TASK-ID --delivery` and inspect the actual destination. Match the file digest, configuration, target and access policy. A passing preflight checks the existing combined result. Do not rebuild, repeat `finish` or reopen review for the handoff alone. It never certifies later edits as the latest build.
2. Already live or uncertain? Check the receipt and live behavior before retrying. Never send again for proof. Resolve missing evidence, drift or conflicts first. Keep explicit recertification and mandatory fresh trials.
3. For new work bind `delivery: {ref: "target", artifact: "dist/bundle.zip"}` at submission. Use one owned visible file, or just `delivery.ref` for other work. Under contention isolate approved files before review via [scratch](setup.md#scratch). Test and send from that copy. Require combined `finish`, real result review when required, final refresh and `REQUEST VERIFIED`.
4. Before sending check permission, doctor, owner, migration order and tested recovery. See [readiness](operate.md#readiness) for first or significant releases. Require current eligibility at the point of upload. Stage risky rollouts. Send approved bytes once. Verify the live version, access and user behavior.
5. For a bound file use a fresh provider observation. Confirm an existing delivery with `status TASK-ID --delivery --receipt FILE`. For an accepted task instead record `move TASK-ID delivered --receipt FILE`. For ref-only work verify the provider receipt and record without the flag. This never deploys. Preserve external evidence on late conflicts. Do not resend.

FILE is an absolute path outside project inputs. Supply only observed `ref`, `sha256` of live bytes, nonsecret `version` and booleans `access` and `behavior` in JSON. No credentials. Local receipts are trusted operator input. Monitor results.

After closing a disposable build from `scratch --release NAME` run `scratch --released NAME` in the parent after publication. Keep evidence separate. Record open issues. Measure value separately.

## communicate
Follow build/produce. Lead with the outcome. State changes, evidence, limits, risks, owners and next actions. Link decisions and artifacts. Separate instructions from background. Perform authorized checks yourself. When documenting a repeatable procedure, give the verified commands, their conditions and when to stop.

## Completion
Identify the delivered version and any remaining obligations.

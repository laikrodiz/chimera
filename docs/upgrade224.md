# Verify a delivery with Chimera 2.24

Chimera separates the version that passed its checks, the review decision and what the destination serves. The agent uses the local commands below. The operator still controls permission and the service that publishes the files.

## Existing projects

Install the full package with the [existing upgrade procedure](getting-started.md#upgrade-an-existing-project). Inspect the preview first. Finish active work with its existing checker. A new checker can make earlier local evidence stale. Keep earlier records and policy. Never rewrite a saved plan or an approval to use the new path.

Existing `delivery: {ref: "display"}` records still work. Check the destination using the project procedure and keep the external evidence. Older records cannot acquire a file binding by attaching a receipt. A change to the target or intended version requires a new plan. Protected GitHub checks and authorization do not change.

## Record the intended file

For a new local release of a single file, put the destination and file on the same task as its acceptance check. Use a visible, regular file in the task's ownership. Use an archive if several files must move together. Include the files and configuration that determine the product served to users.

```yaml
delivery:
  ref: display
  artifact: deliverables/site.zip
```

The plan fixes both names. The result reviewer sees the digest of the bytes that passed. The combined finish still runs the required fresh checks after independent review. An independent reviewer can withdraw a result approval for delivery with `review result TASK-ID --reject` using the approved revision and a concrete finding. A rejection blocks delivery. It cannot undo an upload.

## Confirm or send

Run `status TASK-ID --delivery` to check the local request, approvals, tool versions and delivery blockers. This runs configured environment probes. It does not rerun the test suite or contact the destination itself. An explicit `finish` still requests fresh verification.

Before a new upload check authorization, the requested version and the current destination. If the destination already matches, confirm access and behavior without sending anything. When the request is for the latest work, check that the named release includes that work. Approval for an exact earlier package does not cover a later edit.

A trusted operator or provider supplies a fresh observation in a private JSON file outside tracked project inputs. It has exactly five fields.

- `ref` is the observed destination.
- `sha256` is the lowercase 64-digit SHA-256 digest of the file actually served.
- `version` is a nonsecret provider version identifier.
- `access` and `behavior` are Boolean results of the required live checks.

Use `status TASK-ID --delivery --receipt /absolute/path/to/observation.json` for confirmation. Use `move TASK-ID delivered --receipt /absolute/path/to/observation.json` to record an accepted request after handoff. Inspect the destination after an uncertain upload. Never retry to get a new receipt. A late conflict can leave an observation in private storage without marking the task delivered. Reconcile what happened before taking further action.

The local checker trusts the source and age of the observation. It cannot authenticate the service, prevent an agent from running an external tool, or infer access and behavior from a digest. A provider with no trustworthy byte identity needs independent evidence under the existing procedure.

## Keep simultaneous work separate

For an already approved single release artifact, Chimera can confirm the original file alone when another started task changes its own files after acceptance. It requires the complete original inventory digest, current rules, intact evidence and identical artifact bytes. An unfinished change in the original acceptance remains a blocker. A finished sibling cannot cover a later unverified edit.

If other edits can affect a new release, use `scratch --release LABEL --from TASK-ID` in the parent project before planning. Use an accepted, clean source request. If bytes have changed, supply an exact retained tree with `--source DIR`. Only exact matches qualify. A digest alone cannot restore overwritten files. The returned folder is the root for release planning, review, checks and handoff. Use the same folder and checker throughout. A new isolated release must pass its own required checks. Keep release records there. If contention starts late, repeat verification and review on the isolated version before sending.

Prepare a release only in the original project. A release copy cannot create a second release copy. Older nested copies cannot pass verification or confirm delivery. Only one open copy of the same accepted version is allowed. A copy fixes file contents and checks live project authority. It is not a sandbox. If tools depend on a project-local interpreter, linked packages, absolute paths or shared services, verify that isolation is possible first. An ambiguous source or tool must stop the release.

After delivery or cancellation, close the copy and run `scratch --released LABEL` from the parent. Evidence stays in `.chimera/local/deliveries/LABEL`. A later preparation can retire a saved, idle copy. Unknown changes, active use and missing evidence keep files for inspection. Keep your own rollback assets separately.

See [validation and limits](validation224.md) for what was tested.

# Upgrade to Chimera 2.25

Existing commands and project settings still work. Upgrade the shared skills and the checker in each project that will use measured gains. Update the trusted checker used by continuous integration before relying on the new field. An older checker can ignore it.

## What changes during verification

- For a read-only assessment of active tasks, run `check TASK-ID ...` once with the relevant IDs. This gives a provisional result. For ready changes, use `finish` with the complete request.
- In a full local run, Chimera checks the tasks before it runs a separate combined check. It reports independent failures together. A failed prerequisite blocks its dependents. It also checks the restored defect or original tests when required. An earlier failure keeps the combined check pending.
- A command that also proves a task or runs project-wide keeps that obligation. The engine can run it once under that obligation. No member gets new acceptance on the strength of a pending combined result.
- During the first batch, a task can still have status `active` while a peer runs. Check product outputs. If a task check explicitly names a changing peer record, finish that peer separately first. Do not rely on an undeclared status read.
- A new manual observation still invalidates approval. An unchanged, reusable snapshot command can keep its own result when it cannot read the changed guide or observation. The exception excludes explicit environment inputs. A failed trial, changed input, missing output or required fresh check still needs attention.

## For a measurable improvement

When the request requires a gain, add `improve` to an automated criterion mapped to that request. Give the check a metric, direction and required condition. A check for reporting or preventing a regression does not need this field.

```yaml
proves: [baseline, comparison]
improve: {metric: duration_ms, direction: lower, condition: full}
```

The check must compare the same work under the declared condition. It must enforce the requested threshold, quality and measurement uncertainty. Write one compact result on the last line of its output. Keep the line within 1,500 characters.

```text
CHIMERA_COMPARE {"duration_ms":{"before":42,"after":37,"baseline_condition":"full","candidate_condition":"full","status":"met"}}
```

When the check claims success, the engine also checks both finite numbers, the conditions and the requested direction. A tie cannot prove a gain. When a result requires independent review, each criterion marked `comparison` has its own finding. The reviewer states `met`, `unmet` or `unproven` with evidence. Only met results can receive approval. Plans and ordinary pass or fail results keep their existing format.

The engine cannot establish that the check measured real work or that the plan captured every promise. A check can mislabel a condition. A small numerical difference can come from noise. Use the independent review for those judgments. See the [validation report](validation225.md) for the limits of these trials.

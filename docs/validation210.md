# Chimera 2.10 storage tests

We tested on macOS in disposable project folders and temporary home directories. No live project supplied test files. All 648 tests passed on 2.9.1 before development. All 680 tests passed on 2.10.0, with no skips. The [32 new tests](../tests/test_v2100.py) run alongside the original tests.

## What protects the work

We tested incomplete requests, failed checks, pending independent reviews, later changes to the main project and edits made after collection. The checker kept the copies. After a successful combined check and the required result review, it removed the eligible copies. Repeating verification still worked.

Tests also covered unexpected files, ignored files, Git tracking, links, marked directories, open files, idle preview processes, missing process information and evidence in temporary storage. A failed storage inspection kept the files and left the verification result intact.

For manual cleanup we tested cancellation, ambiguous answers, reused approvals, changed previews, damaged ZIPs and edits during archiving. We used the 2.10 shared helper on a disposable project created by 2.9.1. Canceling left every file intact. After a fresh preview and approval, the ZIP contained a late edit and a new draft. The pinned copy, project output, records and verified handoff remained intact.

## Sol 6.2 and Astra 6.3

Each model worked in a separate initialized project. Both collected two prepared Engineer drafts, verified the whole request and used managed temporary storage. Both marked three disposable local builds successful. Each project kept the most recent two builds, both deliverables, verification records and the original files outside managed storage. The test did not publish anything.

The models then tested failure cases. These trials changed the implementation.

| Model | What the original candidate missed | Result after correction |
|---|---|---|
| Sol 6.2 | A recovery ZIP could omit an empty folder. An extended file attribute could be lost. The preview did not give the recovery path. | All nine targeted checks passed. The ZIP recorded the empty folder and its permissions. The checker kept the copy with unsupported metadata. The preview named the actual ZIP. |
| Astra 6.3 | Removing a checked document's link target could break the verified document. A worker could create nested builds. A preview with a relative path could appear idle. | All three cases passed. The document still passed a second verification. The checker refused nested builds and kept the live preview until shutdown. |

These are focused workflow trials. Independent review was off for the prepared drafts. The regression suite separately tests the required review gate. Test code supplied Yes or No replies to the helper. The host must identify the human sender. We did not test a real chat client's command registration or verify every ZIP extractor's handling of permissions.

## Space and time

We ran five trials per version in alternating order. Each trial used two local Engineer copies of one document project. The project had an 8 MB input and 120 small reference files. We timed preparation, two collections and final verification, including automatic cleanup. We measured file lengths in bytes. These measurements exclude model latency, installation, planning and physical disk sharing.

| Median measurement | 2.9.1 | 2.10.0 |
|---|---:|---:|
| Engineer copies before verification | 17,366,214 bytes | 17,430,058 bytes |
| Engineer copies after verification | 17,366,214 bytes | 0 bytes |
| Other files retained in the work folders | 104,109 bytes | 106,821 bytes |
| Final verification | 0.235 s | 0.494 s |
| Timed workflow | 1.535 s | 1.834 s |

The median workflow took about 0.30 seconds longer. Most of the extra time came at final verification. The new policy reduces retained storage. It still needs space for each simultaneous copy. A larger project or a slower disk can take longer to inspect.

We also tested a synthetic backlog of 72 folders. We used two 2.9.1 Engineer copies and 70 copies in the amendment history layout. Each contained a different private draft. Three had a `.keep` marker. The preview took 3.08 seconds. After approval, archiving and removal took 4.59 seconds. All 69 eligible folders had separate recovery ZIPs. Every draft matched its original. The three pinned copies and the verified handoff remained. The 22,287 eligible files totaled 62,110,548 bytes. ZIPs totaled 230,659 bytes because most inputs still matched the project. Actual savings depend on the files in each project.

## Compatibility

All 60 routing comparisons matched. We checked 17 routes, 44 playbook entries, all five project types and project upgrades from 2.6.0, 2.8.0, 2.8.1, 2.9.0 and 2.9.1. Repeating the upgrade made no further edits. The ordinary software project startup files still total 461 tokens with `o200k_base`. This counts `AGENTS.md`, `PROJECT.md` and the main project skill. It excludes the host skill list, optional references and command output.

We replayed six migration proposals and two unresolved cases from earlier tests. The six round trips restored the originals. The two unresolved cases stayed blocked. A separate 2.9.0 migration followed by a 2.10 upgrade and chat rollback restored all original files. After an upgrade, request a fresh preview before answering a pending cleanup or migration question.

See the [storage guide](upgrade210.md) for what the checker can remove and how to inspect a recovery ZIP.

# Chimera 2.10.1 migration tests

The old preview checked a temporary copy that lacked the target repository's local Git rules. It could ask for confirmation even when Git would hide a required record. In that case, the real installation failed with `unknown record` and rolled back. If only a check input was hidden, installation could succeed with an incomplete set of files.

The [updated preview](upgrade29.md#if-git-hides-required-files) checks existing paths against Git's file list. It asks Git about future paths without creating them. It checks again when the user replies and verifies the installed result before it releases the recovery copy.

## Regression suite

All 680 tests passed before development. All 700 passed on the final candidate, with no skips. The [20 new tests](../tests/test_v2101.py) use disposable projects and temporary home directories on macOS. The original tests are unchanged.

- A blocked preview leaves the project and Git index intact and issues no approval ID. The message shows affected paths and the source of matching exclusions.
- Cases include local, global and nested rules, tracked exceptions, rules that make a path visible again, subprojects, embedded repositories and an unreadable Git index.
- The tests cover hidden records, missing runtime visibility, command files, a partially hidden file pattern, private recovery destinations and unrelated ignored files.
- A visibility change can invalidate approval even if project file contents stay the same. A harmless comment in a local exclusion file does not. A change during installation triggered rollback.

## Independent model trials

**Sol 6.2** built a synthetic project with a mixed workflow document, a business rule, open work, an existing owner, a required review and staged changes. The baseline asked for confirmation and then failed on the first rule. The corrected helper identified all affected areas before approval. After a narrow correction in the fixture, a later change hiding a task invalidated the approval. A fresh preview and simulated confirmation succeeded. The project check and `doctor` passed. The archive stayed private. Rollback restored the original bytes and staging.

**Astra 6.3** ran 22 cases against the final candidate. Twelve stopped before approval, three rejected stale approvals and seven migrated successfully. All seven passed `doctor` and the configured test script. These cases exposed gaps in earlier candidates involving absolute paths, parent directory references, an embedded repository, symbolic links, private filenames and edits to directly named scripts under `vendor/`. The final trials covered each correction.

**Scale trial.** A synthetic repository had 60,021 inventoried files, 109 staged files, 15 proposed records and 14 check inputs. A local rule that hid almost every path blocked the preview. The test harness allowed specific shared paths. Installation then passed with zero warnings. Rollback restored the original inventory fingerprint and preserved all 109 staged files.

## Compatibility and limits

All 60 routing comparisons matched. We checked all five project types and upgrades from 2.6.0, 2.8.0, 2.8.1, 2.9.0, 2.9.1 and 2.10.0. Six earlier migration proposals passed the full migration and rollback sequence. Two unresolved proposals remained blocked. The ordinary project skill and its references are unchanged. Only the manual migration helper runs the new Git checks.

The harness supplied simulated chat replies. No live project was migrated. The helper does not interpret shell programs, infer every file a test runner discovers or inspect the contents of private files and external dependency environments. Declare required project inputs in `files` or `covers`. Direct project files named in a command also receive checks. If a link or the private filename filter prevents inspection, use a regular, reviewable project script. Keep private data outside it.

Git visibility allows local discovery. It does not imply that a file is committed. A local-only `.gitignore` remained effective in the original checkout. Its rules do not travel to a clone unless the file is shared.

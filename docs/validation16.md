# Chimera 1.6 validation

## Regression suite

Before implementation, 1.5 passed 130 unit tests and 48 adversarial tests. The first 16 new tests all failed on that baseline. Further tests covered direct completion, rejections, attribution, Git and non-Git copies, and task names. Version 1.6 passed 154 unit tests and 48 adversarial tests.

Run the suites separately from the source root.

```sh
python3 -m unittest discover -s tests
python3 -m unittest discover -s tests/adversarial
```

[The 24 new tests](../tests/test_v160.py) use the public commands. They include synthetic reviewer names. They test what the checker accepts and rejects. They cannot establish that the reviewer read the request. Older planning tests use explicit review settings to isolate the behavior under test.

## Sol 6.2 trials

Ten fresh sessions exercised development builds. A coordinator supplied the projects and ran integration. The trials tested individual parts of the workflow. They did not measure unattended success rates, cost or speed.

| Trial | Sessions | Observed result |
| --- | ---: | --- |
| Five-task product with privacy requirements | 1 | The plan Verifier rejected checks that accepted placeholders. |
| Three-task product plan | 2 | The first Verifier rejected weak tests for delegation, failure handling and rounding. A fresh Verifier approved the revised plan. |
| Rolling work | 3 | Engineers A and B started in separate copies. After A passed, C became ready while B was still active. C used A’s integrated code. |
| Combined result | 2 | All four checks passed. A Verifier found that a large integer exceeded the Python decimal string conversion limit. The request stayed pending. After the coordinator corrected the sample, a fresh Verifier tested both large values and ordinary cases. Combined finish then reported `REQUEST VERIFIED`. |
| Duration calculation | 2 | The first session fixed the arithmetic but used direct completion. After changes to the instructions and direct checks, the second recorded a bug task and a regression test. Restoring the original file produced 50 instead of 70. |

The assignment name and brief now use the same label, such as `Engineer TASK-007`. This was tested with the command interface after the live trials. A host can still choose its own display name.

## Limits

The checker can match request lines, evidence names and file revisions. It cannot detect an omitted instruction, judge the quality of an assertion or authenticate a local identity. An exit code of 1 after file restoration shows a test failure. A reviewer must determine whether the expected assertion failed. If the host cannot supply required independent sessions, the request stays pending.

# Chimera 1.7 validation

## Automated checks

The 1.6 baseline passed 154 unit tests and 48 adversarial tests. Fifteen of the first 16 new cases failed before implementation. The control case retained one task for a common-cause repair across multiple features. The [1.7 command tests](../tests/test_v170.py) also cover task notes after rejection, edited and restored files, duplicate check commands, stale reasons, changed test evidence, reviewer identity, and superseded instructions.

Run the two suites separately from the source folder.

```sh
python3 -m unittest discover -s tests
python3 -m unittest discover -s tests/adversarial
```

The tests use synthetic reviewer names. They check command behavior. They do not authenticate reviewers or establish that a test captures every user requirement.

## Sol 6.2 trials

Nine fresh sessions used isolated sample projects on development builds. A coordinator prepared the cases and changed the sample pagination code and tests. The agents received the original request and their role. No agent received an expected verdict.

### One feature covering a whole product

A guest-list task owned a folder with a wildcard. The only test registered one guest. Automatic review stopped implementation. The Verifier rejected the missing cancellation, sorted export, privacy protection and combined check. The engine triggered the review. The Verifier identified the missing behavior.

### A correction to a walking guide

The original task required a heading, numbered steps, no links and two endpoints. A later message added an intermediate stop. The Lead used `amend` with a fresh task, retained the first requirement and added the new one. It gave reasons for keeping the component and feature descriptions. The project checks could not establish the specified route. The Lead recorded manual criteria. A separate Verifier read the guide and recorded both observations. The combined request passed. The trial checked the document only.

### An implementation defect and a test defect

1. A plan Verifier rejected a test that accepted zero items with invalid page sizes. The coordinator added those cases and made the criteria explicit. A fresh Verifier approved the revised plan.
2. The coordinator deliberately made the implementation reject only one negative count. All project checks passed. The result Verifier ran an independent test and rejected the result because counts of −2 and −100 returned numbers.
3. After the code was corrected, another Verifier passed the new implementation in its independent trial. It rejected the permanent tests after demonstrating that they still passed the previous faulty implementation.
4. The coordinator preserved the corrected source separately, restored the pre-work state and strengthened the locked tests. The first implementation of `amend` required a new user instruction. A regression test exposed this limitation. The updated command retained the request, review requirement and rejection findings with no invented user correction.
5. The next plan Verifier checked a reference implementation and four faulty variants. The revised tests accepted the reference and caught all four defects.
6. After the coordinator restored the corrected implementation, a fresh result Verifier ran 14 independent cases and showed that the permanent tests caught the earlier guard. The final combined check returned `REQUEST VERIFIED`.

## Limits

Local review names provide attribution. The host must supply separate reviewers. A software witness runs Python with local privileges in a temporary project copy. It can execute other project tools. Only run trusted code. The engine detects skipped assertions and stale evidence. It cannot determine whether an assertion is meaningful. It cannot infer missing project links or recover instructions that the Lead did not submit.

These trials tested selected behaviors. They do not establish an error rate, token savings or a speed comparison.

# Chimera 1.5 validation

This build starts at the 1.4.0 source revision `be6b9879ce3e91770fd4de02d6905c109b54adcd`. It keeps the original engineering principles, playbooks, five project types, persistent records, local observations, multi-agent waves, and protected GitHub gate.

## Regression tests

The unmodified baseline passed 102 unit tests and 48 adversarial tests. Thirteen of the first 15 [planning tests](../tests/test_planning.py) failed before implementation. One positive fixture initially lacked its deliverable. The old coverage check correctly rejected it. The fixture now writes the deliverable.

The final source passed 130 unit tests, including 28 planning tests, and all 48 adversarial tests. The legacy fixtures retain their 1.4 policy without the new planning key. The adoption test and new planning tests exercise the new default. The project health check and the skill link check passed. The protected gate tests use local fixtures. There was no live GitHub deployment.

The planning suite checks skipped plans, missing request lines, one-task products, duplicated outcomes, overlapping scopes, short requests backed by feature records, mixed risks, invalid criteria, stale plans, premature edits, partial delivery, and combined checks. It also checks that a focused feature or common-cause repair can use one task.

Run from the source directory.

```sh
python3 -m unittest discover -s tests -t tests
python3 -m unittest discover -s tests/adversarial
python3 tools/chimera.py doctor
```

Each of the five project types was initialized with the original 1.4 code and upgraded twice. The saved policy, project description, agent bridge and task records stayed byte-identical. The installed command reported 1.5.0 and passed `doctor`. To require plans in an older local project, add `planning: required` to its policy. New local projects have this setting.

## Sol 6.2 trials

Eight fresh Sol sessions used isolated local projects. Each received the project instructions and a user request. They had no access to additional agents for these trials. One session used the baseline. Five used development builds. The final two used the completed engine.

| Build | Request | Observed behavior |
|---|---|---|
| 1.4 | School lending library in one file | Four tests passed. One task covered all operations. |
| 1.5 development | Same lending library | Split catalog and loans into ordered tasks. Four tests and combined verification passed. |
| 1.5 development | List names only with explicit consent | Correct output. Three tests passed. The agent omitted the privacy route. |
| 1.5 development | Visitor guide with personal sign-off | Content checks passed. The task remained unverified pending the owner's decision. |
| 1.5 development | Publish only consenting participants' display names | After routing guidance changed, the agent used feature and privacy together. Three tests passed. The prompt also changed. |
| 1.5 development | Cycling trip log in one file | Separate ride tracking and CSV export tasks. Sol corrected missing task summaries. Six tests and combined verification passed. |
| 1.5 final | Same school lending library | Separate registration and lending contracts, two feature records, two task checks, and a combined command. Five tests passed. |
| 1.5 final | Community booking system with unresolved platform and payment choices | Sol presented an Intent Brief and waited without creating tasks or writing deliverables. |

Independent probes checked invalid operations, registration order, fresh results and isolated library instances. They also checked exact consent handling, input preservation, invalid trip distances, daily totals and CSV bytes. These probes passed.

## Limits

The checker can compare only the text supplied to it. An agent can omit or combine instructions, choose an inappropriate route, or provide a weak test. The final library plan grouped several constraints on one line. The line references established coverage of that line, without proving each clause individually. Testing a new privacy prompt once does not establish a general routing accuracy rate. No speed or token benchmark was run. These trials did not exercise live parallel delegation, protected GitHub approval or every possible route.

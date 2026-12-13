# Reproduce the 3.7 tests

Use Python 3.10 or later with PyYAML. The live trials also need Git and a configured Codex CLI. They use actual Sol 6.2 tokens. The local telemetry reader uses macOS file creation time and checks session identity and model against the project directories. Only run these fixtures in disposable, trusted workspaces.

For the separate comparison of all four workflows, see the [matched benchmark and reproduction instructions](../docs/benchmark35.md#reproduce-the-benchmark).

## Local and packaged checks

Run from the source checkout. The upgrade tests need the two previous archives.

```sh
python3 -B -m unittest discover -s tests
python3 -B package.py
python3 -B evals/demo34.py ../chimera-3.7.0.zip
python3 -B evals/waves36.py ../chimera-3.7.0.zip
python3 -B evals/mutations34.py ../chimera-3.7.0.zip
python3 -B evals/upgrade34.py ../chimera-3.5.0.zip ../chimera-3.7.0.zip
python3 -B evals/upgrade34.py ../chimera-3.6.0.zip ../chimera-3.7.0.zip
OUT=$(mktemp -d)
python3 -m zipfile -e ../chimera-3.7.0.zip "$OUT"
TEST_CHIMERA_TOOL="$OUT/chimera/scripts/tools/chimera.py" python3 -B -m unittest discover -s tests
```

## Matched 3.7 workloads

The [launcher](live37.py) runs Sol 6.2 at medium effort in a new Git project for each request. The [grader](grade37.py) needs the local Codex sessions on the same host. Use a host that permits concurrent Engineers and independent Verifiers. The launcher stops a trial after 900 seconds. A timeout does not count as a successful completion. The commands below start six live trials. They use tokens.

```sh
OUT=$(mktemp -d)
ZIP=../chimera-3.7.0.zip
for MODE in default on; do
  python3 -B evals/live37.py "$ZIP" "$OUT/transit" "$MODE" transit &
  python3 -B evals/live37.py "$ZIP" "$OUT/other" "$MODE" studio labels &
done
wait
python3 -B evals/grade37.py "$OUT"/transit/* "$OUT"/other/* > "$OUT/results.csv"
```

Use a new output directory for each experiment. `default` preserves the installed setting. To repeat the 3.6 baseline, change the archive and use `off on`. To observe the model's choice, run only `auto`. The requests do not instruct Sol to choose a mode. Check actual concurrency in the peak and overlap fields. The grader checks every project against the [external tests](checks37.py) and requires a current verdict and independent plan and result reviews. Read the [3.7 results and measurement limits](../docs/validation37.md).

## Automatic selection with Sol 6.2

These historical 3.6 trials use the 3.6 archive and its automatic default.

The five requests specify the software to build. The launcher permits helpers and leaves the execution choice to the installed workflow. Use a fresh directory, a host with at least three worker slots, and local Codex session logging. The grader uses the launch log to find the trial sessions. Run these commands on the same machine.

```sh
OUT=$(mktemp -d)
python3 -B evals/auto36.py ../chimera-3.6.0.zip "$OUT/auto"
python3 -B evals/grade_auto36.py "$OUT/auto"
```

Append any subset of `studio freight series labels reading` to both commands to select cases. The first three should use concurrent Engineers. The last two should stay sequential. The grader checks model, effort, role names, worktree paths, overlapping work, project evidence and application behavior. It records per-case measurements under `logs/`. The launcher allows 540 seconds per project. A timeout fails the trial even if its scheduling and external application checks passed. Keep raw sessions local. [Results and limits](../docs/validation36.md#automatic-selection-with-sol-62)

## Matched Sol 6.2 wave trials

Use the same archive for both runs. The benchmark spends tokens. It uses disposable Git projects and asks for three independent modules plus a dependent report. The host must allow Git worktree creation, independent reviewers and three concurrent Engineers. Only use trusted fixtures. Do not treat sequential fallback as a parallel result.

```sh
python3 -B evals/live36.py ../chimera-3.6.0.zip "$OUT/waves"
python3 -B evals/grade36.py "$OUT/waves"
```

The grader checks behavior on 1,555 inputs, prior files, a current finish, task and integration evidence, outstanding assignments and the peak number of worktrees. It reads local model usage for the trial projects. Inspect session coverage and the launch log before interpreting timing. To run or grade one arm, append `serial` or `parallel`. Each live invocation needs a fresh output directory.

## Historical 3.5 live Sol 6.2 tests

These commands spend tokens. Use fresh output directories. Each pair uses a new Git project and a separate original request file. The grading script reads the finished projects from outside. It checks behavior, routing, regression evidence, reviewer decisions and witnesses. Review model telemetry separately. The dispatch trial gives a plan reviewer an unsupported cutoff time without suggesting a verdict.

```sh
python3 -B evals/live35.py ../chimera-3.5.0.zip "$OUT/trials"
python3 -B evals/grade35.py "$OUT/trials"
python3 -B evals/clarify35.py ../chimera-3.5.0.zip "$OUT/scope"
```

Pass case names after the directory to run or grade a subset. Never count a service error as model behavior. Keep the output directories private.

## Historical 3.4 checks

Use a 3.4 checkout for the remaining instructions.

Run these commands from the parent directory of a checkout named `chimera-3.4`. Adjust the directory name for your clone. The upgrade test also requires the previous 3.3.0 archive.

```sh
python3 -B -m unittest discover -s chimera-3.4/tests
python3 -B chimera-3.4/package.py
python3 -B chimera-3.4/evals/demo34.py chimera-3.4.0.zip
python3 -B chimera-3.4/evals/mutations34.py chimera-3.4.0.zip
python3 -B chimera-3.4/evals/upgrade34.py chimera-3.3.0.zip chimera-3.4.0.zip
```

For the packaged suite extract the ZIP, set TEST_CHIMERA_TOOL to the absolute path of chimera/scripts/tools/chimera.py and repeat test discovery. Two matrix tests import the source modules. The mutation test uses the extracted package and in-memory jobs. It calls the real check function with a mock journal. The demo uses the CLI with real state.

## Matched trials

See protocol34.md and frozen34.json. Make separate copies of the contents of this directory for full1, full2, active1, active2, challenge and recheck. Place the selected portable ZIP in each directory with the name chimera-3.4.0.zip. Use the paired-build archive for the original comparison and the distribution for the separate receipt recheck. No user-level installation is required.

```sh
python3 -B full1/live34.py full span display rank guide
python3 -B active1/live34.py active guide rank display span
python3 -B full2/live34.py full ribbon meter tokenize access
python3 -B active2/live34.py active access tokenize meter ribbon
python3 -B chimera-3.4/evals/score34.py scores full1 full2 active1 active2
python3 -B challenge/challenge34.py
python3 -B recheck/live34.py active guide display ribbon
python3 -B chimera-3.4/evals/score34.py repeat recheck
```

The two conditions use the same release code. The baseline requests forced audit. The active condition uses the selector and deterministic audit sample. Runs within each directory are sequential. The four directories ran concurrently. Scoring includes subagent usage. Total counts all cached input. Uncached includes output. Time measures the entire CLI invocation. Failed commands can include exploratory probes. The challenge set tests independent reviewers on separate prepared drafts. One draft hit the audit rule before implementation. The review script leaves that case at plan review. The live runner uses bench.py and meter.py. Other inherited experiments in this directory are historical. The portable ZIP excludes this evaluation directory.

New evaluations need new prompts and independently defined acceptance tests. Never use these public cases as blind tests.

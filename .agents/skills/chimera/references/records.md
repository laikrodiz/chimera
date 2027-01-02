# Record model
Use one Markdown file per coherent record with YAML front matter. Keep one authoritative source per durable fact.

## Types
Link related facts to their authoritative record. Use objective for measured value, capability for lasting ability, feature for visible behavior, rule for business conditions, decision for a consequential choice, policy for an authoritative constraint, component for responsibility, process for handoffs and task for bounded change.

## Templates
`new TYPE "Title"` assigns an ID from assets/templates. Replace placeholders before activation. Knowledge progresses draft → active → retired. Decisions start proposed then become accepted or rejected.

## Relationships decide what an agent reads
Use the weakest accurate link. Full context includes constrained_by (rules and policies), governed_by (effective decisions and policies), implements (features, components, processes, capabilities) and acceptance sources. depends_on gives prerequisite status. belongs_to supplies background summaries. supports gives titles. related_to gives IDs.

## Common fields
Keep id stable. Include type, title, summary, status, owner and optional review_by. Objectives need stage, metric, baseline and measure_at. Components and processes describe paths.

Rules, policies and accepted decisions need authority and source. Decisions need recorded_at. Use specific paths or scope: [global]. Keep history. supersedes replaces an entire same-type predecessor. Check continuing duties, risk, scope, paths and dependencies before replacement. Without effective_from an active successor applies immediately. Amend locked tasks.

Set risks for all matches or risk_paths per glob (security, migration, privacy, secrets, dependency, [sequence](design.md#state)). Only narrow indirectly related decisions via context_paths when no other duties apply.

## Action and resource rules
Declare chimera_actions and chimera_resources on both tasks and governing records. Any exact name adds obligations. Discover via `impact --action NAME --resource NAME`. Keep essential protection on paths or global scope.

## Tasks
Local start and GitHub ready freeze outcome, mode, out_of_scope, acceptance, ownership (owns globs), contract links and selectors. Plans lock skills too. Keep progress separate.
Each criterion needs id, source, expect, method and [local mapping](cli.md#submit-tasks). Automated needs check. For critical rules use sensitivity. Manual specifies role, evidence files and optional covers. Critical judgment requires a human.

For a required numeric gain, add `proves: [comparison]` and `improve: {metric: ms, direction: lower, condition: full}` to the automated criterion with request lines. Use lower or higher. Preserve all other proofs. End the command output with one line like this.

```text
CHIMERA_COMPARE {"ms":{"before":42,"after":37,"baseline_condition":"full","candidate_condition":"full","status":"met"}}
```

Include one entry per metric. Use finite numbers. The check must enforce quality, noise and any requested threshold. Set status to unmet or unproven for insufficient evidence. Only met with a strict gain under the declared condition passes.

## Checks in chimera.yml
`checks` names checks. `always` lists those required project-wide.

```yaml
checks:
  unit: {command: [python3, -m, unittest, tests.test_total], covers: [src/total.py], reusable: true, parallel_safe: true, snapshot: [src, tests], timeout: 600}
  service: {command: [python3, tests/check_service.py], reusable: false}
  guide: {builtin: sections, files: [guide.md], require: [Refunds]}
  bad: {against: guide, files: [checks/missing.md]}
```

Inspect each command, including wrappers and fixtures. Use `reusable: true` for repeatable checks on visible files and declared environment inputs. A disposable fixture built inside the check can qualify. A pass can survive later finishes on the same plan. If a separate verification must repeat an observation, use false. Include a probe for external tools such as the actual browser. Use `reusable: false` for live services, independent samples, timing assertions, clocks, uncontrolled randomness, ignored or untracked inputs, task status, persistent side effects or uncertain dependencies. Split costly stable work out of mixed checks when the handoff stays tested. Names, `covers` and `parallel_safe` cannot establish repeatability. Set `parallel_safe: true` on new independent commands after checking shared writes, ports, devices and worker limits. Keep shared resources and timing trials serial. Omit both flags on built-ins. Sensitivity trials run separately.

Ordinary reusable commands depend on the whole project. For a costly local check that needs only specific files, add `snapshot: [src, tests, requirements.txt]` to its reusable command. List all inputs, including scripts, fixtures and configuration. Use exact relative paths. Each root must contain visible files. Keep `covers` within those paths. Chimera checks a temporary copy and discards it. Missing, linked or ignored inputs block the check. Keep environment probes. Use trusted commands that read only the copy. Exclude absolute project paths and editable installs. Fail if expected inputs are absent. This is not a sandbox. Never use a snapshot for external reads, mutable services or generated outputs. When qualifying an expensive repeat, test a clean copy. Break a shared input and confirm detection. Restore it and check recovery. Require no repeat launch on unchanged approved inputs. Keep the original policy if dependencies remain uncertain.

For a reproducible build, list every generated file under `outputs` and run that reusable serial check first. Consumers read the measured files without rebuilding or modifying them.

Other builtins include exists (min_bytes), phrases (require, forbid), links, words (min, max), table (columns, nonempty, min_rows). A phrase check ignores spacing and case. A heading or matching phrase cannot prove meaning. allow_none can pass without a file. Sensitivity samples must fail. Use a glob in `covers` only if the check tests every matching file. With coverage.code_requires_command_check use passing command coverage for changed files. Manual evidence cannot substitute. Store trial evidence under evidence/. Set coverage.component_paths to require mappings.

## Verification environment
Use environment.files for stable inputs and environment.commands for tool versions, including wrapped interpreters and dependencies. Use identical trusted, read-only commands without secrets. Verification and delivery compare output. Status skips commands.

```yaml
environment:
  files: [requirements.txt]
  commands:
    yaml-version: [python3, -c, "import yaml; print(yaml.__version__)"]
```

## Size
Aim for 100–250 words per feature, component or task and 80–150 per decision. Link large evidence.

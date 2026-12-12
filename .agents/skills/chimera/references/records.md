# Project records

Local requests, check reports and decisions are stored under `.chimera/local/`. Keep this directory private. Read it through status, history and evidence. The policy lists project knowledge directories. Active rule, decision and policy files use Markdown with YAML front matter. Give each a unique id, type, status, title, source and authority. Use paths to bind it to affected files. For global policies use `scope: [global]`. Use risks for additional review controls.

## Checks

Define project checks under `checks` in chimera.yml. Use command arrays with explicit covers patterns, an optional timeout in seconds and an optional environment allowlist. Built-in checks include exists, sections, phrases, links, words and table. The `always` list names required checks. Configure real command coverage for software before work. See the [local workflow](cli.md).

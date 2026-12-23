# Chimera

**Chimera helps you build and maintain products with AI agents.** It keeps your requirements, decisions, and test results in your project.

We built Chimera because a project usually lasts longer than one conversation. When you change plans or switch agents, you can see which decisions still apply and what needs another check.

[Get started](docs/getting-started.md) · [Download 2.6.0](https://github.com/laikrodiz/chimera/releases/download/v2.6.0/chimera-2.6.0.zip) · [Upgrade](docs/getting-started.md#upgrade-an-existing-project) · [Release notes](https://github.com/laikrodiz/chimera/releases/tag/v2.6.0)

## How it works

You tell your main agent, the **Lead**, what you want to achieve. Chimera gives the Lead a set of instructions called a **skill**. The Lead reads the relevant project rules, asks you about open decisions, and chooses how to do the work.

Chimera’s **local Python checker** runs your tests and records the results. You can see what passed, what failed, and what still needs review. Chimera marks a planned request as verified only after the required checks and reviews pass. You decide when to deliver.

<picture>
  <source media="(max-width: 600px)" srcset="docs/workflow-overview-mobile.svg">
  <img src="docs/workflow-overview.svg" alt="The Lead answers questions without editing files. Small, reversible changes use existing checks. New or higher-risk work gets a plan, checks, and independent reviews when required.">
</picture>

## What you gain

- **Continuity across sessions.** The Lead keeps your business rules and the reasons behind decisions in plain text files. A new agent can read them and continue the work.
- **Manageable tasks.** Even when working alone, the Lead splits a large request into outcomes you can check separately. A final check covers how the parts work together.
- **Checks matched to the risk.** The Lead links each planned requirement to a test or a recorded observation. Privacy and security rules add specific checks. For recorded software fixes, the test must also catch the original bug.
- **Independent review.** When your project rules require review, one independent agent checks the plan before work begins. Another checks the combined result against your request.
- **Fewer restarts.** Before you change a requirement, Chimera shows which tasks need revision or fresh checks. Unrelated work can continue. Affected tasks keep their files and history. Chimera checks the revised result as a whole.
- **Parallel work.** Agents can work on independent tasks in separate project copies. Independent tests can also run together, even with one agent.

## How to begin

[Install Chimera](docs/getting-started.md#install-chimera) and open your project with an AI agent that can read files and run commands. Ask the agent to record the project’s purpose and connect your checks. You can use Chimera for [software, documents, processes, and research](.agents/skills/chimera/references/kinds.md).

Independent reviews and parallel agents require separate sessions. Teams can also [require checks and approvals before merging on GitHub](.agents/skills/chimera/references/guide.md).

**Run only trusted code.** Local checks have your access to files and the network. A passing result covers only the checks and observations you configured.

[Changing requirements](docs/upgrade26.md) · [Command reference](.agents/skills/chimera/references/cli.md) · [How we tested Chimera](docs/validation26.md)

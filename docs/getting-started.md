# Get started with Chimera

You need Python 3.10 or later and an agent that can read project files and run commands. Independent reviews require separate agent sessions.

- If your project has `chimera.yml`, ask your agent to check the installation. [Upgrade the project](#upgrade-an-existing-project) if necessary.
- If your agent already has the shared Chimera skill, ask it to set up a new project and [connect your checks](#connect-your-checks).
- Otherwise, use the installation steps below.

## Install Chimera

These commands work on macOS and Linux. Run them in the same terminal so the package path and Python environment stay available.

### Prepare the package

Download [chimera-2.6.0.zip](https://github.com/laikrodiz/chimera/releases/download/v2.6.0/chimera-2.6.0.zip) and [SHA256SUMS](https://github.com/laikrodiz/chimera/releases/download/v2.6.0/SHA256SUMS) into the same folder. Open that folder in your terminal and check the download.

```sh
shasum -a 256 -c SHA256SUMS
```

If the check reports `OK`, extract the package and install its Python dependency.

```sh
python3 -m zipfile -e chimera-2.6.0.zip chimera-2.6.0
PACKAGE="$PWD/chimera-2.6.0/chimera"
python3 -m venv chimera-2.6.0/.venv
. chimera-2.6.0/.venv/bin/activate
python3 -m pip install -r "$PACKAGE/requirements.txt"
python3 "$PACKAGE/tools/chimera.py" --version
```

Check that the version is `2.6.0`. Keep this Python environment active when you run your agent.

If your agent reads skills from `~/.agents/skills`, you can install the shared skill there. Each project keeps its own version of Chimera.

```sh
python3 "$PACKAGE/tools/chimera.py" update --install
```

### Add Chimera to a project

For a protected GitHub branch, read the [branch protection guide](../.agents/skills/chimera/references/guide.md) before setup. That workflow uses `--workflow github` and the [GitHub checks](../integrations/github/chimera-gate.yml).

For local work, replace the path with your project folder. Use `software` for code or choose another [project type](../.agents/skills/chimera/references/kinds.md). The other options are `document`, `process`, `research` and `general`.

```sh
PROJECT="/absolute/path/to/your/project"
python3 "$PACKAGE/tools/chimera.py" --root "$PROJECT" init --kind software
cd "$PROJECT"
python3 .chimera/chimera.py doctor
```

For a new software project, `doctor` reports that no checks are configured. The next step resolves this warning.

### Connect your checks

1. Open a new agent session in the project. Ask the agent to record who the project serves and how it should work in `PROJECT.md`.
2. Ask it to find the existing checks and connect them in `chimera.yml`. Review the commands before you run them. Local checks have your access to files and the network.
3. Confirm that each command runs real tests and that `covers` matches the files it tests. List project-wide checks under `always`. Run `python3 .chimera/chimera.py doctor` again to check the configuration.

Describe the result you want and any rules the agent must preserve. At the end, check which requirements passed and which still need work or review.

## Upgrade an existing project

Finish pending work. Back up your project, including the private evidence in `.chimera/local/`. For a 1.x installation, read the [migration notes](upgrade20.md) first.

[Prepare the new package](#prepare-the-package). In the same terminal, go to the folder that contains your project's `chimera.yml`. Preview the upgrade.

```sh
python3 "$PACKAGE/tools/chimera.py" --root . init --upgrade --dry-run
```

Review the findings about project documentation and preserve any custom edits. If the preview matches your intent, apply the upgrade and check the installation.

```sh
python3 "$PACKAGE/tools/chimera.py" --root . init --upgrade
python3 .chimera/chimera.py --version
python3 .chimera/chimera.py doctor
```

Start a new agent session to load the updated instructions. Keep the project runtime and `.chimera/install.json` in Git. Keep `.chimera/local/` private. A new clone needs fresh local evidence.

## Further reading

- [Project settings and commands](../.agents/skills/chimera/references/cli.md) · [Independent reviews](../.agents/skills/chimera/references/cli.md#review-selection)
- [How to choose checks](../.agents/skills/chimera/references/routing.md#common-routes) · [Parallel checks](upgrade241.md#choose-independent-checks) · [Parallel agents](../.agents/skills/chimera/references/coordinate.md#delegate)
- [Revising requirements](upgrade26.md) · [Resuming work](upgrade22.md#resume-and-deliver) · [Updates and recovery](upgrade22.md)

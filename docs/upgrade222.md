# Use Chimera 2.22 locally

The [five product skills](product-skills.md) share the existing project checker. You can use the main skill alone. The full installation also provides five optional shortcuts. You do not need to convert a project to ask for advice or an assessment.

## Choose the installation you need

- **Full source archive** (`chimera-2.22.0.zip`). Use this for the shared installation, named shortcuts, migration and cleanup.
- **Single skill archive** (`chimera-2.22.0-skill.zip`). Import the `chimera/` folder in an agent that supports it. Ask for any of the five outcomes by name or in ordinary language. This archive omits sibling commands.

Use a trusted package. Check its checksum against the accompanying `SHA256SUMS`. For a Mac or Linux terminal with Python 3.10 or later, start in the folder containing the source ZIP and checksums. Use a new extraction folder.

```sh
shasum -a 256 --ignore-missing -c SHA256SUMS
python3 -m zipfile -e chimera-2.22.0.zip chimera-2.22.0
PACKAGE="$PWD/chimera-2.22.0/chimera"
python3 -m venv chimera-2.22.0/.venv
. chimera-2.22.0/.venv/bin/activate
python3 -m pip install -r "$PACKAGE/requirements.txt"
python3 "$PACKAGE/tools/chimera.py" --version
```

Check for `chimera-2.22.0.zip: OK` and version `2.22.0`. Keep that Python environment available to your agent.

## Install the shared skills

Run this only if you want to change your own installation.

```sh
python3 "$PACKAGE/tools/chimera.py" update --install
```

The installer manages `~/.agents/skills/` and adds shortcuts under `~/.claude/skills/` if that directory exists separately. No provider settings change. Start a new session. If the host cannot discover the shortcuts, use `$chimera` and name the outcome. Codex and Claude metadata reserve the shortcuts for direct use. Other hosts can interpret the metadata differently.

The installer leaves unrelated shortcuts and links alone. Check any “Kept existing” messages before using a name. For a conflict with a locally modified managed file, preserve your edits and resolve the difference before retrying. After an interruption, wait for the installer to stop. Use the same extracted package.

```sh
python3 "$PACKAGE/tools/chimera.py" update --recover
python3 "$PACKAGE/tools/chimera.py" update --install
```

Recovery restores interrupted writes. The second command completes the installation. Recovery stops if it would discard later edits.

## Existing projects

A shared installation leaves project files alone. Existing update settings still apply. A compatible update can run before new recorded work. Pinned projects stay pinned. A shortcut can use the missing procedure from the shared installation while keeping the project's own rules, checks and version.

For an authorized manual upgrade, finish pending work first. Keep a backup of local customizations. In the project folder run the preview, inspect the changes, then apply and check the installation.

```sh
python3 "$PACKAGE/tools/chimera.py" --root . init --upgrade --dry-run
python3 "$PACKAGE/tools/chimera.py" --root . init --upgrade
python3 .chimera/chimera.py doctor
```

The upgrade installs the five procedures under the configured skill folder. It adds no project shortcuts and requires no new policy or record format. If the project upgrade was interrupted, use `init --recover` from the package before retrying. See the [validation report](validation222.md) for what was tested.

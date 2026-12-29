# Use Chimera 2.23.1 locally

The patch changes how the five [product skills](product-skills.md) locate guidance. The agent should read applicable rules in full, consult further instructions when the work needs them and leave unrelated manuals closed. A requested format takes priority over optional preview notes. The Python verification rules, project settings and record formats stay the same.

For a new installation follow [the setup guide](getting-started.md#install-chimera). The full archive is `chimera-2.23.1.zip`. The main skill alone is `chimera-2.23.1-skill.zip`. Use a trusted package and its matching checksum list.

To update the shared skills, download the [full release and checksums](https://github.com/laikrodiz/chimera/releases/tag/v2.23.1). Start in the download directory and use a Python environment with the project requirements installed.

```sh
shasum -a 256 --ignore-missing -c SHA256SUMS
python3 -m zipfile -e chimera-2.23.1.zip chimera-2.23.1
PACKAGE="$PWD/chimera-2.23.1/chimera"
python3 "$PACKAGE/tools/chimera.py" --version
python3 "$PACKAGE/tools/chimera.py" update --install
```

Check for version `2.23.1`. Start a new session. Existing projects keep their update policy. For pinned projects see [manual upgrade and recovery](getting-started.md#upgrade-an-existing-project). Projects on 2.17.0 need no data migration. [Check snapshot inputs](upgrade219.md#before-upgrading-a-project-with-snapshot-checks) before upgrading. If installation stops midway, use `update --recover` for the shared installation or `init --recover` for a project. Preserve custom files. The [comparison](validation2231.md) explains what changed in practice.

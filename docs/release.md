# Prepare a local Chimera release

Run `evals/release.py` from the source checkout. It prepares files for review.
Only the maintainer can authorize publication or a workstation update.
Use trusted source and previous release files. The temporary homes isolate
settings and test data. They do not sandbox code.

The Lead and both Verifiers need the same checkout and command environment.
For different terminals, agree on one trusted tool path. On a Mac with
Homebrew in `/opt/homebrew`, each participant can define this helper at the
source root before planning. Adjust the tool path for your system.

```sh
chimera_source_python() {
  env -i HOME="$HOME" PATH="$PWD/.venv/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin" \
    CHIMERA_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1 python3 -B "$@"
}
```

In that case use `chimera_source_python` in place of `python3` for all
Chimera and preparation commands. Check the tool paths before starting.
If the environment changes at review, restore it. If the change is
intentional, verify again. Do not copy a previous approval.

## Before development

Use a virtual environment with the packages in `requirements.txt`. Put its
Python first on PATH. The source suites also need Git and Node.js. One test
checks a JavaScript regression. A missing tool stops verification. These
contributor requirements do not apply to projects that install Chimera.

Put the published [2.14.0 source archive](https://github.com/laikrodiz/chimera/releases/download/v2.14.0/chimera-2.14.0.zip)
and [SHA256SUMS](https://github.com/laikrodiz/chimera/releases/download/v2.14.0/SHA256SUMS)
in `.chimera/local/release-inputs/2.14.0/`. The regression suite uses this
specific version. Leave the ZIP intact.

For the direct upgrade and automatic updater tests, put the published
[2.24.0 source archive](https://github.com/laikrodiz/chimera/releases/download/v2.24.0/chimera-2.24.0.zip)
and [checksum list](https://github.com/laikrodiz/chimera/releases/download/v2.24.0/SHA256SUMS)
in `.chimera/local/release-inputs/2.24.0/`. In each input folder, run
`shasum -a 256 --ignore-missing -c SHA256SUMS`. Confirm that the named
source ZIP passes. The upgrade tests also check the published digests.

The public 2.26.1 release uses 2.24.0 as its packaging baseline. The
[development trials](validation2261.md) compared the checker with the
intermediate 2.26.0 build. See [upgrade guidance](upgrade2261.md) for
pending deliveries and recovery.

Use Chimera for changes to this project. Record the request, use the relevant
feature and process records, plan the checks and obtain independent review.
For a GitHub release with several assets, put the release URL in
`delivery.ref` at submission. The reference identifies the destination.
It does not authorize publication. A different target needs a new plan.
For a release of one visible, owned file, you can also
[bind the reviewed file to the destination](upgrade224.md#record-the-intended-file).
Keep local preparation separate from publication.

## Prepare

After the work is ready, supply one member of the reviewed request, a trusted
earlier source ZIP with a matching checksum list and a new folder name outside
the checkout. The parent must exist. This example uses the verified
2.24.0 package from the previous step.

```sh
python3 evals/release.py TASK-001 --baseline .chimera/local/release-inputs/2.24.0/chimera-2.24.0.zip --out ../prepared
```

Use this command for the combined finish. If it requests result review,
give the full request to a fresh Verifier. After approval, repeat the command
once. Do not launch the suites separately.

The two source suites use the explicit `snapshot` lists in chimera.yml.
Chimera copies the selected project files into private temporary directories.
Discovery and test workers use separate copies and homes. They cannot see
reports, task history or local evidence in those copies. A new suite input
outside the listed paths needs an explicit entry. Keep each suite self-contained.
The runner compares discovered and
executed tests. Only the documented interpreter-specific syntax check can
skip on Python below 3.12. All adversarial tests must run.

On the same plan, final acceptance can reuse a clean suite result if the
source, tests, environment and evidence still match. Changes or unknown
inputs to the suites require fresh checks. Git and Node versions are part of the evidence.
An edit under docs/ still changes the reviewed version. It requires the
applicable documentation checks and fresh result review. It can reuse
the source suites because their copies exclude that directory.
Doctor and package tests still run at acceptance. A current whole-request
receipt allows another local package without another finish. The packager
still checks inputs, archive contents, fresh installation and upgrade.
Resolve stale or failed results through Chimera. Keep review records intact.

The source archive includes public project files. Private state, project tasks
and business records stay local. Keep private data outside source folders.
Name new deliverables explicitly in the task. Before running the suite, the
command lists unexpected files in public folders. Inspect each file. If it
belongs in this release and you have permission to stage it, use
`git add -- path/to/file`. Keep private drafts outside public folders.
After content changes, verify the request again.
The main skill ZIP contains the installed skill and engine only.
Use the full source ZIP for the migration and cleanup commands.

## Inspect the result

Check `validation.json` for the versions, source file count and installation
results. Run `shasum -a 256 -c SHA256SUMS` inside the output folder. Inspect
both archives before authorizing a release.

A failure before publication of the local folder leaves the selected output
unused. If a folder already exists, inspect it and choose a new destination.
After an abrupt process stop, inspect any private staging directory left next
to the output. The tool never replaces a prior release.

## Publish an approved release

Confirm the repository, branch and version with the owner. Compare the exact Git
tree to the source ZIP, including paths, file contents and executable bits.
Exclude private task records and evidence. If the branch changed, check the
new revision before proceeding. Never replace an existing release or tag.

Before sending, run `python3 .chimera/chimera.py status TASK-ID --delivery`
and inspect GitHub. If the expected version is already live, check the
published files and access instead of publishing again. If the release
is incomplete, compare the remote state with the approved version before
continuing. A new build needs its own verification.

After authorization, push the matching commit and annotated tag together.
Upload the full ZIP, skill ZIP, `validation.json` and `SHA256SUMS` to a draft.
Check the uploaded files against the local hashes before publishing. The updater
uses the full ZIP and the digest from GitHub.

Confirm the live branch, tag and release. Download the assets again and verify
their checksums. Record the receipt before marking the task delivered. If a
transfer was interrupted, inspect the remote result before retrying. Keep the
prior release available and correct published errors in a new version.

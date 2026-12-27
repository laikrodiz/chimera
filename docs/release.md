# Prepare a local Chimera release

Run `evals/release.py` from the source checkout. It prepares files for review.
Only the maintainer can authorize publication or a workstation update.
Use trusted source and previous release files. The temporary homes isolate
settings and test data. They do not sandbox code.

## Before development

Use a virtual environment with the packages in `requirements.txt`. Put its
Python first on PATH. The test homes cannot see user site packages.

The upgrade regression uses a fixed 2.13.0 development snapshot. To run it,
download [the test inputs](https://github.com/laikrodiz/chimera/releases/download/v2.14.0/chimera-2.14.0-test-inputs.zip)
and [SHA256SUMS](https://github.com/laikrodiz/chimera/releases/download/v2.14.0/SHA256SUMS)
from the 2.14.0 release. In the download directory, run
`shasum -a 256 --ignore-missing -c SHA256SUMS`. Confirm that
`chimera-2.14.0-test-inputs.zip` passes. Extract it into
`.chimera/local/release-inputs/` in the source checkout. The folder should now
contain `chimera-2.13.0.zip` and its own `SHA256SUMS`. The test pins the
snapshot digest. Users who only install Chimera can skip these test inputs.

Use Chimera for changes to this project. Record the request, use the relevant
feature and process records, plan the checks and obtain independent review.
Run the source checks through the existing completion command. The unit runner
splits the same discovery across isolated processes. The adversarial suite
runs separately. Do not start a second suite during a review.

## Prepare

After the work is ready, supply one member of the reviewed request, a trusted
earlier source ZIP with a matching checksum list and a new folder name outside
the checkout. The parent must exist.

```sh
python3 evals/release.py TASK-001 --baseline .chimera/local/release-inputs/chimera-2.13.0.zip --out ../prepared
```

The command can run the normal combined finish for active work. A pending
review stops preparation. Follow the printed instruction with a fresh
Verifier. After approval, repeat the command. The source project runs its
checks fresh at final acceptance because they exercise local tools, Git and
temporary environments. If the request already has
current completion evidence, the command checks that evidence without
launching the suite again. Resolve stale or failed results through Chimera.
Do not delete or edit the review records.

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

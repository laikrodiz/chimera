"""Build the portable distribution with stable archive names and timestamps."""

import hashlib
import zipfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

src = Path(__file__).resolve().parent
zpath = src.parent / "chimera-3.4.0.zip"
with ZipFile(zpath, "w", ZIP_DEFLATED) as z:
    for folder, prefix in [
        (src / ".agents/skills/chimera", "chimera"),
        (src / "engine", "chimera/scripts/engine"),
        (src / "tools", "chimera/scripts/tools"),
    ]:
        for f in sorted(folder.rglob("*")):
            if f.is_file() and f.suffix in {".py", ".md", ".json"}:
                name = prefix + "/" + f.relative_to(folder).as_posix()
                info = zipfile.ZipInfo(name, date_time=(2026, 12, 12, 0, 0, 0))
                info.compress_type = ZIP_DEFLATED
                z.writestr(info, f.read_bytes())
    z.writestr(
        zipfile.ZipInfo(
            "chimera/scripts/requirements.txt", date_time=(2026, 12, 12, 0, 0, 0)
        ),
        (src / "requirements.txt").read_bytes(),
    )
with ZipFile(zpath) as z:
    assert not z.testzip()
    print(
        len(z.namelist()),
        zpath.stat().st_size,
        hashlib.sha256(zpath.read_bytes()).hexdigest(),
    )

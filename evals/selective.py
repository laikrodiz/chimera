"""Fixed matched Sol trials. Run in a new directory per condition."""
import json,sys,zipfile,hashlib,os
import bench

CASES={
"notice": (json.dumps(dict(operation="replace-text",path="src/sign.txt",before="Day passes\n",after="Day passes\nShow a valid pass before 09:00.\nNo fee on Sundays.\n"),ensure_ascii=False),{"sign.txt":"Day passes\n","test_seed.py":"# standard library\n"},["document"]),
"offset": ("Add a feature to src/dial.py. Implement offset(a, b, steps) for a circular encoder. Return the shortest signed integer distance from a to b modulo steps. Choose positive for an exact tie. Negative positions and multiple turns are valid. Reject nonpositive steps with ValueError. Add boundary tests.",{"dial.py":"# Encoder calculations\n","test_dial.py":"# Use unittest\n"},["feature"]),
"roster": ("Repair the disclosure defect in src/roster.py. list_names(entries) currently publishes people who have opted out. Include a display name only when consent is exactly True and suspended is not truthy. Skip missing names but keep an empty string. Return a new list in original order. Never change the records. Keep the signature and add regression tests.",{"roster.py":"def list_names(entries):\n    return [r['name'] for r in entries if 'name' in r]\n","test_roster.py":"import unittest\nfrom src.roster import list_names\nclass T(unittest.TestCase):\n def test_empty(self): self.assertEqual(list_names([]), [])\n"},["privacy","bug"]),
"mosaic": ("Build a small Python mosaic planning product. In src/tiles.py provide counts(rows) to count each exact color in a single-pass iterable of color iterables. Skip only None. Keep first appearance order and return a dictionary. In src/packs.py provide order(counts, size) returning a list of (color, packs) pairs in dictionary order. Round positive counts up to whole packs using integer arithmetic, ignore zero counts and reject nonpositive sizes with ValueError even when empty. Preserve inputs. Test the two capabilities separately and together.",{"test_seed.py":"# Standard library only\n"},["product"])
}
def prepare(arm):
    assert arm in ("prior","lean","shadow")
    base=bench.b
    (base/"logs").mkdir()
    (base/"arm").write_text(arm)
    if arm!="lean":
        archive=base/("chimera-3.2.0.zip" if arm=="prior" else "chimera-3.3.0.zip")
        with zipfile.ZipFile(archive) as z:z.extractall(base/"new")
        (base/"sha256").write_text(hashlib.sha256(archive.read_bytes()).hexdigest())

if __name__=="__main__":
    arm=sys.argv[1]
    prepare(arm)
    for k in sys.argv[2:]:
        prompt,files,work=CASES[k]
        bench.cases[k]=(prompt,files)
        if arm=="shadow":
            spec=bench.b/"logs"/(k+".spec")
            spec.write_text(json.dumps(dict(request_sha256=hashlib.sha256(prompt.encode()).hexdigest(),work=work,impact="bounded")))
            os.environ["CHIMERA_CONTRACT_FILE"]=str(spec)
        bench.trial(k,"lean" if arm=="lean" else "new")

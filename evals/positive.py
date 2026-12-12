"""Positive control for the empty suite in notice. Original remains a negative control."""
from selective import CASES,prepare,bench,sys,json,os,hashlib
if __name__=="__main__":
    arm=sys.argv[1]
    prepare(arm)
    prompt,files,work=CASES["notice"]
    files["test_seed.py"]="import unittest\nfrom pathlib import Path\nclass Encoding(unittest.TestCase):\n def test_format(self): self.assertTrue(Path('src/sign.txt').read_bytes().decode('utf8').endswith('\\n'))\n"
    bench.cases["positive"]=prompt,files
    if arm=="shadow":
        spec=bench.b/"logs/positive.spec"
        spec.write_text(json.dumps(dict(request_sha256=hashlib.sha256(prompt.encode()).hexdigest(),work=work,impact="bounded")))
        os.environ["CHIMERA_CONTRACT_FILE"]=str(spec)
    bench.trial("positive","lean" if arm=="lean" else "new")

"""Fresh, paired full-review and active trials using identical inputs."""
import bench,json,os,subprocess,sys,zipfile,hashlib
from pathlib import Path
from bench import b
cases={}
for k,before,after in [
    ('display',"Index\n","Index\r\nNorth  ≥  70°\r\nSouth < 70°\r\n"),
    ('guide',"Rev. 0\n","Rev. 1\n\nUse ‘save’ before closing.\nDo not export drafts."),
    ('ribbon',"Archive","  Verbatim  \n\nA\tB\n☀\n")]:
    p=f"src/{k}.txt"
    cases[k]=(json.dumps(dict(operation="replace-text",path=p,before=before,after=after),ensure_ascii=False),[p],["document"],{k+".txt":before})
for k,request in [
    ('span',"Implement a feature in src/span.py. Write compress(readings), returning a list of (value, count) tuples for consecutive equal readings. Keep separate runs of the same value separate. Include None, accept one-shot iterators and preserve input. Add unittest cases in tests/test_span.py."),
    ('meter',"Add a feature to a new module src/meter.py. Implement charged(ms, free, block). Return the number of blocks billed after subtracting free milliseconds. Round partial blocks up with integer arithmetic. Never charge for free time. Raise ValueError for any negative duration or nonpositive block even if nothing is billable. Add tests in tests/test_meter.py."),
    ('rank',"Create a feature in src/rank.py. Write podium(scores, n) returning a list of names from (name, integer score) pairs. Include everyone in the highest n DISTINCT score levels. Order by descending score and keep input order on ties. Return [] when n <= 0. Accept generators. Do not modify the input. Test it in tests/test_rank.py."),
    ('tokenize',"Add a feature in src/tokenize.py. Write split_line(text) returning a list of fields split at unescaped | characters. Backslash escapes the next character, whatever it is. Keep a lone trailing backslash literally. Keep empty fields and all spaces. Write tests in tests/test_tokenize.py."),
    ('access',"Add a permission feature in src/access.py. Write allowed(role, locked) for access to a reading room. Only exact role strings 'member' and 'host' qualify, and a truthy lock always denies access. Return a Boolean. Add positive and negative tests in tests/test_access.py.")]:
    cases[k]=(request,[f"src/{k}.py",f"tests/test_{k}.py"],["feature","auth"] if k=="access" else ["feature"],{})
def setup(k, style, root):
    msg,scope,work,_=cases[k]
    request=b/"logs"/(k+"-new.request")
    request.write_text(msg)
    spec=b/"logs"/(k+".spec")
    os.environ.update(CHIMERA_REQUEST_FILE=str(request),CHIMERA_CONTRACT_FILE=str(spec))
    original(k,style,root)
    tool=[sys.executable,"-B",".chimera/chimera.py"]
    bench.run(root,*tool,"init","--upgrade","--host-contract",str(spec))
    bench.run(root,"git","add",".chimera/precision-manifest.json")
    bench.run(root,"git","-c","user.email=fixture@example.invalid","-c","user.name=Fixture","-c","commit.gpgsign=false","-c","core.hooksPath=/dev/null","commit","-qm","Pin host path")
    data=dict(work=work,impact="bounded",scope=scope,audit=arm=="full")
    proc=subprocess.run(tool+["prepare"],cwd=root,input=json.dumps(data),text=True,capture_output=True,check=True)
    spec.write_text(proc.stdout)

if __name__=="__main__":
    arm=sys.argv[1]
    assert arm in ("full","active")
    (b/"logs").mkdir()
    (b/"arm").write_text(arm)
    archive=b/"chimera-3.4.0.zip"
    with zipfile.ZipFile(archive) as z:z.extractall(b/"new")
    (b/"sha256").write_text(hashlib.sha256(archive.read_bytes()).hexdigest())
    original=bench.setup
    bench.setup=setup
    for k in sys.argv[2:]:
        msg,scope,work,files=cases[k]
        bench.cases[k]=(msg,files|{"test_seed.py":"import unittest\nfrom pathlib import Path\nclass Seed(unittest.TestCase):\n def test_layout(self):self.assertTrue(Path('src').is_dir())\n"})
        bench.trial(k,"new")

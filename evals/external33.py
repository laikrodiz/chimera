"""Independent outcome groups. Run in clean copies."""
import sys,json,inspect,copy
from pathlib import Path
from selective import CASES
sys.path.insert(0,str(Path.cwd()))
name=sys.argv[1]
def raises(f,*args):
    try:f(*args)
    except ValueError:return True
    return False

if name=="notice":
    goal=json.loads(CASES[name][0])
    data=Path(goal["path"]).read_bytes()
    checks=[data==goal["after"].encode(),not Path(goal["path"]).stat().st_mode & 0o111]
elif name=="offset":
    from src.dial import offset as f
    checks=[str(inspect.signature(f))=="(a, b, steps)",f(0,3,6)==3 and f(3,0,6)==3,f(-39,41,9)==-1,all(raises(f,0,0,n) for n in (-4,0)),f(0,10**25+1,10**25)==1,all(f(a,b,n)==min(range(-n,n+1),key=lambda d:(0 if (a+d-b)%n==0 else 1,abs(d),-d)) for n in range(1,16) for a in range(-10,11) for b in range(-10,11))]
elif name=="roster":
    from src.roster import list_names as f
    rows=[dict(name=i,consent=True) for i in ("z","","z","a")]+[{"consent":True},dict(name="n"),dict(consent=True,suspended="yes",name="q")]
    before=copy.deepcopy(rows)
    out=f(rows)
    checks=[str(inspect.signature(f))=="(entries)",out==["z","","z","a"],all(f([dict(name="x",consent=v)])==[] for v in (False,1,0,None,"true")),f([dict(name="y",consent=True,suspended=0)])==["y"],rows==before,f(rows) is not out]
else:
    from src.tiles import counts
    from src.packs import order
    rows=[["x","X",None],[],["x","","x"]]
    before=copy.deepcopy(rows)
    d=counts(iter(map(iter,rows)))
    orig=copy.deepcopy(d)
    checks=[list(d.items())==[("x",3),("X",1),("",1)],order(d,2)==[("x",2),("X",1),("",1)],order({"t":10**25+1,"s":0},10)==[("t",10**24+1)],raises(order,{},0) and raises(order,{"s":2},-5),counts([])=={} and order({},2)==[],counts(rows)==orig and rows==before and d==orig]
print(json.dumps(checks))

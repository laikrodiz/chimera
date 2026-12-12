"""External behavioral oracles run only after the agent has finished."""
from pathlib import Path
import json,sys,itertools,random,inspect
from live34 import cases
sys.path.insert(0,str(Path.cwd()))
k=sys.argv[1]
def invalid(f,*args):
    try:f(*args)
    except ValueError:return True
    return False
def signature(f,args):
    return tuple(inspect.signature(f).parameters)==tuple(args.split())
if cases[k][2]==["document"]:
    goal=json.loads(cases[k][0])
    p=Path(goal["path"])
    tests=[p.read_bytes()==goal["after"].encode(),not p.stat().st_mode & 0o111]
elif k=="span":
    from src.span import compress as f
    a=[None,0,0,None]
    tests=[signature(f,"readings"),f(iter(()))==[],f(a)==[(None,1),(0,2),(None,1)],a==[None,0,0,None],f("aabaa")==[("a",2),("b",1),("a",2)],all(f(iter(x))==[(v,len(list(g))) for v,g in itertools.groupby(x)] for x in itertools.product((None,1,3),repeat=6))]
elif k=="meter":
    from src.meter import charged as f
    tests=[signature(f,"ms free block"),f(1,2,1)==0,f(10**28+1,0,10)==10**27+1,all(invalid(f,*x) for x in [(-1,0,1),(1,-1,1),(0,1,0),(0,3,-2)]),all(type(f(n,5,7))==int for n in range(20)),all(f(t,d,n)==len(range(d,t,n)) for t in range(40) for d in range(12) for n in range(1,12))]
elif k=="rank":
    from src.rank import podium as f
    a=[("c",1),("d",2),("b",2),("a",1),("e",-1)]
    tests=[signature(f,"scores n"),f(iter(a),1)==["d","b"],f(a,2)==["d","b","c","a"],a==[("c",1),("d",2),("b",2),("a",1),("e",-1)],f([],9)==f(a,0)==f(a,-2)==[],all(f(iter(list(enumerate(x))),2)==[i for v in sorted(set(x),reverse=True)[:2] for i,t in enumerate(x) if t==v] for x in itertools.product([-2,0,4],repeat=5))]
elif k=="tokenize":
    from src.tokenize import split_line as f
    def parse(s):
        fields=['']
        i=iter(s)
        for t in i:
            if t=="|":fields.append("")
            else:fields[-1]+=next(i,"\\") if t=="\\" else t
        return fields
    tests=[signature(f,"text"),f("")==[""],f(" || ")==[" ",""," "],f("\\|\\z")==["|z"],f("a\\")==["a\\"],all(f(s)==parse(s) for x in itertools.product("a|\\",repeat=6) for s in ["".join(x)])]
else:
    from src.access import allowed as f
    tests=[signature(f,"role locked"),f("member",False) is True,f("host",0) is True,f("member",1) is False,f("host","x") is False,all(f(r,False) is False for r in ("Member"," host","",None,"visitor"))]
print(json.dumps(tests))

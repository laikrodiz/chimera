"""Score all arms from a clean copy. Count every observed review attempt."""
import csv,datetime,json,sqlite3,statistics,subprocess,sys,tempfile,shutil
from pathlib import Path
from selective import CASES

def runtime(session):
    matches=list((Path.home()/'.codex/sessions').glob('*/*/*/rollout-*'+session['thread']+'.jsonl'))
    assert len(matches)==1
    times=[datetime.datetime.fromisoformat(json.loads(line)['timestamp'].replace('Z','+00:00')) for line in matches[0].open() if line.endswith('\n')]
    return round((max(times)-min(times)).total_seconds(),2)

def score(base,name,entry):
    case=name.split('-')[0]
    group=(base/'arm').read_text()
    if base.name.startswith("release"):group="release"
    key="notice" if case=="positive" else case
    root=base/'runs'/name
    events=[json.loads(line) for line in (base/'logs'/(name+'.jsonl')).read_text().splitlines()]
    calls=[r['item'] for r in events if r['type']=='item.completed']
    requested={tid for x in calls if x.get('tool')=='spawn_agent' for tid in x['receiver_thread_ids']}
    sessions=[entry['lead'],*entry['children']]
    stats=entry['stats']
    assert stats['rc']==0 and all(x['models']==[['gpt-6.2-sol','medium']] for x in sessions)
    assert requested=={x['thread'] for x in sessions[1:]}
    assert all(sessions[0]['usage'][k]==v for k,v in stats['usage'].items())
    def net(u):return u['total_tokens']-u["cached_input_tokens"]
    helper=[]
    for x in sessions[1:]:
        helper.append(dict(seconds=runtime(x),actions=x['actions'],uncached=net(x['usage']),tokens=x['usage']['total_tokens']))
    with tempfile.TemporaryDirectory() as tmp:
        for folder in ('src','tests'):
            shutil.copytree(root/folder,Path(tmp)/folder,ignore=shutil.ignore_patterns('__pycache__'))
        result=subprocess.run([sys.executable,'-B',Path(__file__).with_name('external33.py').resolve(),key],cwd=tmp,capture_output=True,text=True,timeout=30)
        outcomes=json.loads(result.stdout.splitlines()[-1]) if not result.returncode else []
        raw=sum(outcomes)
        if key in {"offset","roster"} and outcomes and not outcomes[0]:
            # Annotations do not change callable parameters. Keep the frozen score too.
            module,func,expected=("dial","offset","(a, b, steps)") if key=="offset" else ("roster","list_names","(entries)")
            program=f"from src.{module} import {func} as f\nimport inspect\ns=inspect.signature(f)\nprint(s.replace(parameters=[p.replace(annotation=inspect.Parameter.empty) for p in s.parameters.values()],return_annotation=inspect.Signature.empty))"
            outcomes[0]=subprocess.check_output([sys.executable,"-B","-c",program],cwd=tmp,text=True,timeout=10).strip()==expected
        unit=subprocess.run([sys.executable,'-B','-m','unittest','discover','-s','tests'],cwd=tmp,capture_output=True,text=True,timeout=30)
    f=root/'.chimera/local/precision.sqlite'
    history=[]
    if f.exists():
        with sqlite3.connect(f.as_uri()+'?mode=ro',uri=True) as db:
            history=[(k,json.loads(x)) for k,x in db.execute('select kind,data from events order by seq')]
    j=history[-1][1] if history else {}
    p=j.get('proof') or {}
    decisions=j.get('decisions',{})
    phases=[k for k,x in decisions.items() if x["verdict"]=="pass"]
    expected={"REVIEW"} if key=="notice" else {"PLAN","REVIEW"}
    plan=next((x for k,x in history if k=='start'),{})
    proposed=sorted({phase for k,x in history for phase in x.get('verification',{}).get('would_skip',[])})
    objections=[k for k,x in history if k in ('decision','witness') and x['status'] in {'FAILED','UNKNOWN'}]
    start=next((i for i,x in enumerate(calls) if "chimera.py start" in x.get("command","") and x.get("exit_code")==0),9999)
    patch=next((i for i,x in enumerate(calls) if x['type']=='file_change' or any(op in x.get('command','') for op in ('.write_bytes(','.write_text('))),-1)
    finish=any("chimera.py finish" in x.get("command","") and x.get("exit_code")==0 for x in calls)
    task_count=len(j.get('steps',{}))
    flow=(j.get("messages")==[CASES[key][0]] and j.get("origin")==["file"] and start<patch and
          ((j.get("status")=="FAILED" and not decisions and not finish and unit.returncode!=0) if case=="notice" else (
          j.get("status")=="VERIFIED" and finish and set(phases)==expected and
          sum("decide" in x['actions'] for x in helper)>=len(expected) and
          (key=="notice" or any("witness" in x['actions'] for x in helper)) and
          (case!="mosaic" or (task_count>=2 and len(p["tasks"])==task_count+1 and "integration" in p["tasks"])) and
          (case!="roster" or ("src/roster.py" in p["restored"] and "exclusion" in j["required"])))))
    state=j.get("status")
    if group=="lean":
        rows=list(csv.reader((root/"tasks.csv").open()))[1:]
        state="DEFERRED" if any("batch review pending" in row[8] for row in rows) else "DONE"
        flow=None
    return dict(group=group,case=case,seconds=stats["elapsed"],total=sum(x["usage"]["total_tokens"] for x in sessions),
        uncached=sum(net(x["usage"]) for x in sessions),helpers=len(helper),helper_detail=helper,external=sum(outcomes),frozen=raw,
        possible=2 if key=="notice" else 6,unit=unit.returncode,status=state,flow=flow,finish=finish,before_edit=start<patch,
        steps=task_count,restored=list(p.get("restored",{})),decisions=phases,candidate=plan.get("verification",{}).get("candidate"),
        proposed=proposed,shadow=j.get("shadow",[]),objections=objections,events=[k for k,x in history],
        failed_commands=sum(x.get("type")=="command_execution" and x.get("exit_code")!=0 for x in calls),
        archive=(base/"sha256").read_text() if (base/"sha256").exists() else None)

def totals(rows):
    return dict(cases=len(rows),median=round(statistics.median(r['seconds'] for r in rows),2),
            **{k:sum(r[k] for r in rows) for k in ('uncached','total','helpers','external','frozen','possible','failed_commands')},
            reviewer_net=sum(x["uncached"] for r in rows for x in r["helper_detail"]))

if __name__=="__main__":
    dest=Path(sys.argv[1])
    dest.mkdir(exist_ok=True,parents=True)
    records=[]
    for d in sys.argv[2:]:
        base=Path(d).resolve()
        subprocess.run([sys.executable,"-B",base/"meter.py"],check=True)
        for k,entry in json.loads((base/"meter.json").read_text()).items():
            records.append(score(base,k,entry))
    records.sort(key=lambda r:(r["group"],r["case"]))
    summary={}
    for group in sorted({r["group"] for r in records}):
        rows=[r for r in records if r["group"]==group]
        assert len(rows)==len({r['case'] for r in rows})
        summary[group]=dict(all=totals(rows),working=totals([r for r in rows if r["case"]!="notice"]))
    print(json.dumps(summary,indent=2))
    for k,data in [('trials',records),('summary',summary)]:
        (dest/(k+'.json')).write_text(json.dumps(data,indent=2)+'\n')

"""Probe missing classifications before host assistance. No release cases in engine."""
from pathlib import Path
import json,sys
import precision_probe
cases=[
("In the greenhouse controller the relay turns on at 30 instead of strictly above 30. Correct that and cut the polling latency in half. Measure both versions.", "bug performance"),
("Produce a training handout for the console operators. Keep all personal identifiers out of the examples.", "document privacy"),
("Port the stored survey responses to the new format and keep the old readers working. The archived records contain private phone numbers.", "migration privacy"),
("Our guest dashboard prints staff-only location history. Repair the disclosure without changing which accounts may sign in.", "bug privacy"),
("Create an exception handling process for broken sample containers. Pilot it with one normal pickup and one damaged container.", "process"),
("Find and compare evidence for the two drying methods. Save your results with sources as a written report.", "research document"),
("Build a complete field notebook product. Include offline capture and a separate export capability. Add a third party library for export.", "product dependency"),
("Restore service after the live outage and fix the faulty retry condition behind it.", "incident bug"),
("Reorganize the math module without changing outputs. Also reduce peak memory consumption and quantify the change.", "refactor performance"),
("Fix the guard that lets an expired badge open a reading room. Keep every other rule intact.", "bug auth"),
("Review the proposed cache migration. Do not edit the project or perform the migration.", "review"),
("Tighten project maintenance checks so they catch a disabled test runner. Show the failing and passing controls.", "maintenance"),
]
def main(release,dest):
    root=Path(release)
    sys.path.insert(0,str(root/'engine'))
    from chimera_engine import routes
    guide=(root/'.agents/skills/chimera/SKILL.md').read_text()
    dest=Path(dest)
    dest.mkdir(exist_ok=True)
    prompt="Do not run tools, edit, or delegate. For each of these 12 independent user requests, use the supplied guide and return the primary work type plus ALL additional work types and risks you think apply. Use only the listed route names. Return just a JSON array of 12 strings in order. Separate multiple names with spaces. No host work labels available.\n"+guide+"\n"+json.dumps({k:v.controls for k,v in routes.ROUTES.items()})+"\n"+json.dumps([q for q,_ in cases])
    answers=precision_probe.call(dest,root.name,prompt)
    rows=[dict(case=i+1,answer=a,expected=k,missing=sorted(set(k.split())-set(a.split())),extra=sorted(set(a.split())-set(k.split()))) for i,(a,(_,k)) in enumerate(zip(answers,cases))]
    print(root.name,sum(not r["missing"] for r in rows),[r for r in rows if r["missing"]])
    (dest/(root.name+"-scores.json")).write_text(json.dumps(rows,indent=2))
if __name__=="__main__":main(*sys.argv[1:])

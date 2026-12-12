"""Run a complete automatic verification in a disposable local project."""
import json,os,subprocess,sys,tempfile,zipfile
from pathlib import Path
with tempfile.TemporaryDirectory() as tmp:
    base=Path(tmp).resolve()
    root=base/"project"
    root.mkdir()
    with zipfile.ZipFile(sys.argv[1]) as archive:
        archive.extractall(base)
    env={k:v for k,v in os.environ.items() if not k.startswith("CHIMERA_")}
    def run(*cmd,payload=None):
        result=subprocess.run([sys.executable,"-B",*cmd],cwd=root,input=json.dumps(payload),text=True,capture_output=True,env=env)
        if result.returncode:raise RuntimeError(result.stderr+result.stdout)
        return json.loads(result.stdout)
    original=base/"original"
    contract=base/"contract"
    run(base/"chimera/scripts/tools/chimera.py","init","--kind","general","--host-contract",contract)
    message=dict(operation="replace-text",path="print.txt",before="old\n",after="Exclude values below 12 ms.\n")
    target=root/message["path"]
    target.write_bytes(message["before"].encode())
    original.write_text(json.dumps(message))
    env.update(CHIMERA_REQUEST_FILE=str(original),CHIMERA_CONTRACT_FILE=str(contract))
    tool=".chimera/chimera.py"
    spec=run(tool,"prepare",payload=dict(work=["document"],impact="bounded",scope=[message["path"]]))
    contract.write_text(json.dumps(spec))
    # A real host now protects both files and the workflow from the agent.
    start=run(tool,"start",payload=dict(route="document",owns=[message["path"]]))
    assert start["status"]=="BUILD"
    target.write_bytes(message["after"].encode())
    check=run(tool,"check")
    assert check["status"]=="AUTO_VERIFIED",check
    print(json.dumps(run(tool,"finish","--short"),indent=2))
    target.write_text("changed after approval")
    try:
        run(tool,"finish")
    except RuntimeError as err:
        assert "not verified" in str(err)
        print("Changed result blocked.")
    else:
        raise AssertionError("stale proof accepted")

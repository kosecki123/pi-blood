"""macOS: compare a fixed answer using a loopback Pi fixture and the Codex fixture."""
import json
from pathlib import Path
import os
import re
from statistics import median
import subprocess
import tempfile
import threading
import time

from reference import PI, ROOT, Model, ThreadingHTTPServer

def measure(cmd, env, cwd, expected):
    times, rss = [], []
    for i in range(6):
        before = time.monotonic()
        run = subprocess.run(["/usr/bin/time","-l",*cmd],cwd=cwd,env=env,
                             text=True,capture_output=True,stdin=subprocess.DEVNULL,check=True)
        elapsed = time.monotonic()-before
        if expected:
            assert run.stdout.strip()==expected,run.stdout
        if i:
            times.append(elapsed*1000)
            rss.append(int(re.search(r"(\d+)\s+maximum resident set size",run.stderr)[1]))
    return round(median(times),1),round(median(rss)/1048576,1)

with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(("127.0.0.1",0),Model) as srv:
    srv.case = "text"
    threading.Thread(target=srv.serve_forever,daemon=True).start()
    agent=Path(tmp)/"agent"
    agent.mkdir()
    (agent/"models.json").write_text(json.dumps({"providers":{"fixture":{
        "api":"openai-completions","baseUrl":f"http://127.0.0.1:{srv.server_port}/v1",
        "apiKey":"fixture","models":[{"id":"test","contextWindow":32768}]}}}))
    env={"HOME":tmp,"PI_OFFLINE":"1","PI_CODING_AGENT_DIR":str(agent),
         "PATH":str(ROOT/"tests")+":"+os.environ["PATH"]}
    for name,binary,extra in [("pi",PI,["--model","fixture/test","-ne","-ns","-nc","-np","--no-mcp","--no-approve"]),
                              ("pi-blood",ROOT/"bin/pi-blood",[])]:
        size = sum(path.stat().st_size for path in binary.resolve().parent.rglob("*.js")) if name=="pi" else binary.stat().st_size
        print(name,size,"bytes", "startup (ms, MiB)",
              measure([binary,"--version"],env,tmp,None),
              "offline turn (ms, MiB)",
              measure([binary,*extra,"--no-session","-p","Solve 2 + 2"],env,tmp,"4"))
    srv.shutdown()

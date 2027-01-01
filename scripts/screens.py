"""Exercise the actual PTY and replay its exact output through xterm.js."""
import base64
import json
from pathlib import Path
import subprocess
import sys
import time
import unittest

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/"tests"))
from test_terminal import TerminalTests

frames={}
class Replay(TerminalTests):
    def run_case(self,mode,case):
        frames[mode+"-"+case]=steps=[]
        t=self.open(case,"--tui-mode",mode)
        screen="alternate" if mode=="fullscreen" else "normal"
        def frame(*contains,size=None,closed=False):
            t.read(.07)
            payload=dict(wire=base64.b64encode(t.wire).decode(),contains=contains,screen="normal" if closed else screen)
            if size:payload.update(cols=size[0],rows=size[1])
            steps.append(payload)
            t.wire=b""
        frame("Start a conversation","Ask Pi","pi-blood")
        t.send("show\r")
        if case=="cancel":
            t.expect("Working")
            frame("Working")
            t.send("\x1b")
            t.expect("Interrupted")
            frame("Interrupted")
        elif case=="disconnect":
            t.expect("disconnected")
            frame("disconnected","Stopped")
        else:
            t.expect("Ready")
            frame("Hello","Ready")
            t.send("\x1b[1;5H")
            t.expect("Result")
            frame("print(42)","show")
            t.resize(37,11)
            t.expect("You")
            frame("show","Result",size=(37,11))
            t.resize(92,26)
            t.expect("pi-blood")
            frame("Result","print(42)",size=(92,26))
            t.send("\x1b[1;5F")
            t.read(.1)
            frame("Ready","Hello")
            t.send("/settings\r")
            t.expect("Terminal mode")
            frame("Settings","Theme","Terminal mode")
            t.send("\x1b")
            t.read(.15)
            frame("Ready")
        t.exit()
        frame(closed=True)

for mode in ("regular","fullscreen"):
    for case in ("rich","disconnect","cancel"):
        test=Replay()
        test.setUp()
        try:test.run_case(mode,case)
        finally:test.doCleanups()

p=subprocess.run(["node",root/"scripts/replay.cjs"],text=True,input=json.dumps(frames),
                 capture_output=True)
if p.returncode:
    print(p.stderr[-2500:])
    sys.exit(1)
data=json.loads(p.stdout)
(root/".local/screens.json").write_text(json.dumps(data,ensure_ascii=False,indent=2))
print(sum(len(v) for v in data.values()),"xterm.js frames passed")

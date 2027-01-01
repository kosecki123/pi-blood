"""Live terminal-emulator smoke test. Creates a disposable isolated tmux server."""
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import time

root=Path(__file__).resolve().parents[1]
binary=Path(os.environ.get("PI_BLOOD_TEST_BINARY",root/"bin/pi-blood")).resolve()
address="pi-blood-test-"+str(os.getpid())
frames={}


def tmux(*args,check=True):
    p=subprocess.run(["tmux","-L",address,"-f","/dev/null",*args],check=check,text=True,
                     capture_output=True,timeout=4)
    return p.stdout


def screen(label,*terms):
    until=time.monotonic()+5
    while time.monotonic()<until:
        content=tmux("capture-pane","-p","-t","demo")
        if all(word in content for word in terms):
            time.sleep(.16)
            stable=tmux("capture-pane","-p","-t","demo")
            if not all(word in stable for word in terms):
                continue
            content=stable
            if not label.endswith(("-shell","-restored")):
                if not content.splitlines()[0].strip().startswith("π") or content.count("›") != 1:
                    continue
            frames[label]=content
            return
        time.sleep(.05)
    raise AssertionError((terms,content))


def run(tmp,mode,case):
    env=["env","PI_BLOOD_HOME="+str(tmp/"state"),"CASE="+case,
         "PATH="+str(root/"tests")+":"+os.environ["PATH"]]
    cmd=shlex.join(env+[str(binary),"--tui-mode",mode,"--no-session"])
    command='before=$(stty -g); '+cmd+'; test "$(stty -g)" = "$before" && echo restored; /bin/sh -i'
    label=mode+"-"+case+"-"
    tmux("new-session","-d","-s","demo","-x","92","-y","25","-c",str(tmp),command)
    try:
        screen(label+"idle","Ask Pi","Start a conversation")
        tmux("send-keys","hello","Enter")
        if case=="cancel":
            screen(label+"work","Working")
            tmux("send-keys","Escape")
            screen(label+"cancel","Interrupted","Ask Pi")
        elif case=="disconnect":
            screen(label+"offline","disconnected")
        elif case=="rich":
            screen(label+"stream","Ready","Hello")
            for n in range(10):
                tmux("resize-window","-x",str(24+5*n),"-y",str(8+n))
                time.sleep(.035)
            tmux("resize-window","-x","87","-y","28")
            tmux("send-keys","C-Home")
            screen(label+"top","Result","print(42)")
            tmux("send-keys","C-End")
            screen(label+"bottom","Ready","Hello")
            tmux("send-keys","/settings","Enter")
            screen(label+"settings","Theme","Terminal mode")
            tmux("send-keys","Escape")
            time.sleep(.2)
        tmux("send-keys","C-d")
        screen(label+"restored","restored")
        tmux("send-keys","printf 'OK-%s' terminal","Enter")
        screen(label+"shell","OK-terminal")
    finally:
        tmux("kill-session","-t","demo",check=False)


with tempfile.TemporaryDirectory() as tmp:
    for mode in ("regular","fullscreen"):
        for case in ("rich","disconnect","cancel"):
            run(Path(tmp),mode,case)
(root/".local/tmux.json").write_text(json.dumps(frames,ensure_ascii=False,indent=2))
print(len(frames),"tmux frames passed")

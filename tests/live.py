"""Opt-in subscription smoke test. Runs model-selected shell commands in a temporary directory."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

BINARY = Path(__file__).resolve().parents[1] / "bin/pi-blood"

def run(directory, *args, piped=""):
    env = {k:v for k,v in os.environ.items() if k in
           ("HOME","PATH","LANG","TERM","TMPDIR","CODEX_HOME","USER")}
    env["PI_BLOOD_HOME"] = str(directory.parent / "state")
    p = subprocess.run([BINARY, *args, "--timeout", "150"], cwd=directory,
                       input=piped, env=env, text=True, capture_output=True, timeout=170)
    if p.returncode:
        raise AssertionError((p.returncode,p.stderr,p.stdout[-500:]))
    return p.stdout.strip()


def demo(root, mode):
    directory = root / mode
    directory.mkdir()
    (directory / "add.py").write_text("def add(a, b):\n    return a - b\n")
    test = "from add import add\nassert add(3, 2) == 5\nprint('green')\n"
    (directory / "check.py").write_text(test)
    def check():
        return subprocess.run(["python3","-B","check.py"], cwd=directory, capture_output=True).returncode
    assert check() != 0
    reply = run(directory,"--mode",mode,"--allow-shell","-p",
                "First run exactly python3 -B check.py with bash. Read add.py. "
                "Fix the bug with the edit tool, rerun exactly python3 -B check.py. "
                "Do not change check.py or other files. Reply briefly with the result.")
    assert check() == 0,reply[-500:]
    assert (directory / "check.py").read_text() == test
    assert sorted(x.name for x in directory.iterdir()) == ["add.py","check.py"]
    if mode == "json":
        rows = [json.loads(s) for s in reply.split("\n")]
        assert rows[-1]["type"] == "agent_settled"
        print([r["toolName"] for r in rows if r["type"]=="tool_execution_start"])
    else:
        print("Verified fix:",reply)
    context = run(directory,"-c","--no-tools","-p",
                  "Which file did you change in the last task? Only give its filename.")
    assert "add.py" in context,context
    print("Resumed session:",context)


if __name__ == "__main__":
    import sys
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        probe = root / "login-check"
        probe.mkdir()
        assert run(probe, "status").startswith("Signed in with ChatGPT")
        for mode in sys.argv[1:] or ["text","json"]:
            demo(root,mode)

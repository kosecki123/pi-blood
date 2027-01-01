"""Check the action inventory against Pi, without running upstream code."""
from pathlib import Path
import re
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
pin = "908099a644af9602a1f1bf1e92b4cd6d31f91af6"
pi = Path(sys.argv[1]) if len(sys.argv)>1 else root/".local/pi"
assert subprocess.check_output(["git","rev-parse","HEAD"],cwd=pi,text=True).strip()==pin
docs = pi/"packages/coding-agent/docs"
def guide(name):
    return (docs/f"{name}.md").read_text()

def source(name):
    return (root/f"src/{name}.blood").read_text()

commands = re.findall(r"^\| `(/[\w-]+)",guide("slash-commands"),re.M)
keys = re.findall(r"^\| `([^`|]+)` \|",guide("keybindings"),re.M)
rpc = re.findall(r"^### (\w+)$",guide("rpc-commands"),re.M)
usage = re.findall(r"^## (.+)$",guide("usage"),re.M)
assert len(commands)==26 and len(keys)==90 and len(usage)==9
matrix=(root/"docs/compatibility.md").read_text()
for cmd in commands:
    assert f'"{cmd}"' in source("commands"),cmd
    assert f'`{cmd}`' in matrix,cmd
for action in keys:
    assert action+"|" in source("bindings"),action
for op in rpc:
    assert f'"{op}"' in source("rpc"),op
tests = (root/"tests/test_terminal.py").read_text()+(root/"tests/test_rpc.py").read_text()
for name in re.findall(r"`(test_\w+)`",matrix):
    assert f"def {name}(" in tests,name
print(f"Pi {pin[:7]} inventory: {len(commands)} commands, {len(keys)} keybinding IDs, {len(rpc)} RPC names, {len(usage)} usage sections.")
print("This verifies the inventory. Behavioral coverage is recorded separately.")

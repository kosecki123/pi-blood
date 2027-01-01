"""Build a separate copy with a fresh compiler store; no installed binary is used."""
from pathlib import Path
import subprocess
import tempfile
import shutil
import sys

root=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as base:
    copy=Path(base)/"pi-blood"
    copy.mkdir()
    for directory in ("src","native","tests","scripts","licenses"):
        shutil.copytree(root/directory,copy/directory,ignore=shutil.ignore_patterns("__pycache__"))
    for f in ("Makefile","package.blood","LICENSE","THIRD_PARTY_NOTICES.md"):
        shutil.copy2(root/f,copy/f)
    (copy/".local").mkdir()
    for f in (root/".local").glob("blood-*.tar.gz"):
        shutil.copy2(f,copy/".local"/f.name)
    subprocess.run(["make","bootstrap","build"],cwd=copy,check=True)
    subprocess.run([sys.executable,"-m","unittest","discover","-v","-s","tests"],cwd=copy,check=True)
    if "--live" in sys.argv:
        subprocess.run([sys.executable,"tests/live.py"],cwd=copy,check=True)

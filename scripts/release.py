"""Build and test the committed macOS source, then stage private release assets."""
import argparse
import gzip
import hashlib
import io
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "kosecki123/pi-blood"
ASSET = "pi-blood-macos-arm64.tar.gz"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def notices(root):
    parts = [(root / "THIRD_PARTY_NOTICES.md").read_bytes()]
    for file in sorted((root / "licenses").rglob("*")):
        if file.is_file():
            parts.extend([b"--- " + file.relative_to(root).as_posix().encode() + b" ---",
                          file.read_bytes()])
    return b"\n\n".join(parts)


def checksums(files):
    return "".join(f"{digest(data)}  {name}\n" for name, data in files.items()).encode()


def friend_bundle(tag, files):
    """One portable download for people without repository access."""
    readme = f"""Pi Blood {tag} for Apple Silicon Macs running macOS 15 or later

Open Terminal in this folder and run

  sh install.sh --with-codex

The script checks the adjacent archive, installs Pi Blood in ~/.local/bin and
uses OpenAI's installer for Codex CLI only if the command is missing.
Leave out --with-codex to manage Codex yourself. This ZIP needs no GitHub login.

For this terminal, run

  export PATH="$HOME/.local/bin:$PATH"
  pi-blood login

Choose Sign in with ChatGPT. Skip login if you already use Codex with ChatGPT.
Open the project folder in Terminal and try

  pi-blood --read-only

Run pi-blood to allow project file edits. --allow-shell permits unsandboxed
commands with your account permissions. Prompts and tool output go to ChatGPT.
The executable is ad hoc signed and has no Apple notarization.
"""
    payload = io.BytesIO()
    with zipfile.ZipFile(payload, "w") as z:
        contents = {**files, "SHA256SUMS": checksums(files), "START-HERE.txt": readme.encode()}
        for name, data in contents.items():
            info = zipfile.ZipInfo(f"pi-blood-{tag}/{name}")
            info.external_attr = 0o100644 << 16
            z.writestr(info, data)
    return payload.getvalue()


def package(root, binary, tag, repo):
    """Allow only the release binary and notices into the distribution."""
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag):
        raise ValueError("Use a stable vX.Y.Z release tag.")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9][A-Za-z0-9._-]*", repo):
        raise ValueError("Expected OWNER/REPOSITORY.")
    payload = io.BytesIO()
    with tarfile.open(fileobj=payload, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        for name, data, mode in (("pi-blood", binary.read_bytes(), 0o755),
                                 ("LICENSE", (root / "LICENSE").read_bytes(), 0o644),
                                 ("THIRD_PARTY_NOTICES.txt", notices(root), 0o644)):
            info = tarfile.TarInfo(name)
            info.mode, info.size = mode, len(data)
            tar.addfile(info, io.BytesIO(data))
    archive = gzip.compress(payload.getvalue(), mtime=0)
    script = (root / "scripts/install.sh.in").read_text().replace("@REPO@", repo)
    script = script.replace("@TAG@", tag).replace("@SHA256@", digest(archive))
    subprocess.run(["/bin/sh", "-n"], input=script, text=True, check=True)
    assets = {ASSET: archive, "install.sh": script.encode()}
    assets[f"pi-blood-{tag}-macos-arm64.zip"] = friend_bundle(tag, assets)
    assets["SHA256SUMS"] = checksums(assets)
    return assets


def build(repo):
    if (platform.system(), platform.machine()) != ("Darwin", "arm64"):
        sys.exit("Build this package on an Apple Silicon Mac.")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    print(f"Building {commit} for {repo}", flush=True)
    with tempfile.TemporaryDirectory(prefix="pi-blood-release-") as tmp:
        folder = Path(tmp)
        source = subprocess.check_output(["git", "archive", "--format=tar", commit], cwd=ROOT)
        with tarfile.open(fileobj=io.BytesIO(source)) as archive:
            archive.extractall(folder, filter="data")
        cache = folder / ".local"
        cache.mkdir()
        # bootstrap.sh checks the archive digest before extraction.
        for file in (ROOT / ".local").glob("blood-*-macos-arm64.tar.gz"):
            shutil.copyfile(file, cache / file.name)
        env = dict(os.environ, BLOOD_CPU="generic", MACOSX_DEPLOYMENT_TARGET="15.0")
        for name in ("BLOOD", "PI_BLOOD_TEST_BINARY"):
            env.pop(name, None)

        def run(*cmd, capture=False):
            return subprocess.run(cmd, cwd=folder, env=env, check=True, text=True,
                                  stdout=subprocess.PIPE if capture else None).stdout

        run("make", "bootstrap", "check", "build")
        binary = folder / "bin/pi-blood"
        version = run(binary, "--version", capture=True).strip()
        if not version.startswith("pi-blood "):
            sys.exit("Unexpected executable version.")
        tag = "v" + version.removeprefix("pi-blood ")
        run("codesign", "--verify", "--strict", binary)
        run("lipo", "-verify_arch", "arm64", binary)
        if not re.search(r"\bminos 15\.0\b", run("otool", "-l", binary, capture=True)):
            sys.exit("Check the macOS deployment target before packaging.")
        for notice in ("LICENSE", "THIRD-PARTY-NOTICES.md", "UNICODE-LICENSE.txt"):
            if (cache / notice).read_bytes() != (folder / "licenses/blood" / notice).read_bytes():
                sys.exit(f"Refresh the bundled Blood notice for {notice}.")
        run(".local/blood", "test", "--release")
        run(sys.executable, "-m", "unittest", "discover", "-s", "tests")
        files = package(folder, binary, tag, repo)
        dest = ROOT / "dist" / tag
        dest.mkdir(parents=True, exist_ok=True)
        if any(p.name not in files or not p.is_file() or p.is_symlink() for p in dest.iterdir()):
            sys.exit(f"Unexpected files in {dest}. Check the output directory.")
        for name, data in files.items():
            path = dest / name
            path.write_bytes(data)
            path.chmod(0o755 if name == "install.sh" else 0o644)
        print(f"Prepared {dest} for {repo} {tag} at {commit}")
        print(files["SHA256SUMS"].decode(), end="")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=REPOSITORY, help="GitHub OWNER/REPOSITORY")
    build(parser.parse_args().repo)

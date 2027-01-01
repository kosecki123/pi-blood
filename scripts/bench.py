"""Compare Pi and Pi Blood on macOS with local, deterministic model fixtures."""
import argparse
import ctypes
import fcntl
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import select
from statistics import median
import struct
import subprocess
import sys
import tempfile
import termios
import threading
import time

from memory import measure
from reference import PI, ROOT, Model, ThreadingHTTPServer

BLOOD = Path(os.environ.get("PI_BLOOD_TEST_BINARY", ROOT / "bin/pi-blood")).resolve()
FIXTURE = ROOT / "tests" / "codex"
PI_ARGS = ["--model", "fixture/test", "-ne", "-ns", "-nc", "-np", "--no-mcp", "--no-approve"]
COMMON = ["--no-tools", "--no-session"]
MIB = 2**20
TURNS = 10


def environment(folder, server):
    agent = folder / "agent"
    agent.mkdir()
    provider = {"api": "openai-completions", "baseUrl": f"http://127.0.0.1:{server.server_port}/v1",
                "apiKey": "fixture", "models": [{"id": "test", "contextWindow": 32768}]}
    (agent / "models.json").write_text(json.dumps({"providers": {"fixture": provider}}))
    return {"HOME": str(folder), "PI_OFFLINE": "1", "PI_CODING_AGENT_DIR": str(agent),
            "PI_BLOOD_HOME": str(folder / "state"), "TERM": "xterm-256color",
            "LANG": "en_US.UTF-8", "PATH": str(FIXTURE.parent) + os.pathsep + os.environ["PATH"]}


def timed(command, env, cwd, expected):
    start = time.perf_counter()
    result = subprocess.run(["/usr/bin/time", "-l", *command], env=env, cwd=cwd, timeout=20,
                            capture_output=True, text=True, stdin=subprocess.DEVNULL, check=True)
    elapsed = (time.perf_counter() - start) * 1000
    if result.stdout.strip() != expected:
        raise RuntimeError(f"{command[0].name} returned an unexpected result")
    rss = re.search(r"(\d+)\s+maximum resident set size", result.stderr)
    if not rss:
        raise RuntimeError("Missing macOS /usr/bin/time RSS measurement")
    return round(elapsed, 3), int(rss[1]) / MIB


def terminal(command, env, cwd, server):
    """Measure settled sessions. Require each numbered reply to appear in the terminal."""
    lib = ctypes.CDLL("/usr/lib/libproc.dylib")
    master, slave = os.openpty()
    proc = None

    def drain(seconds, marker=None):
        deadline = time.monotonic() + seconds
        wire = bytearray()
        while (left := deadline - time.monotonic()) > 0:
            if proc.poll() is not None:
                raise RuntimeError(f"{command[0].name} exited early")
            if select.select([master], [], [], min(left, 0.05))[0]:
                wire.extend(os.read(master, 65536))
                if marker and marker in wire:
                    return
        if marker:
            raise RuntimeError(f"{command[0].name} did not render {marker!r}")

    def snapshot(label):
        rows = measure(proc.pid, lib)
        if set(rows) != {proc.pid}:
            raise RuntimeError(f"{command[0].name} did not settle to one process at {label}")
        rss, footprint = rows[proc.pid]
        return {f"{label}_rss_mib": rss / MIB, f"{label}_footprint_mib": footprint / MIB}

    try:
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 30, 100, 0, 0))
        proc = subprocess.Popen(command, env=dict(env, CASE="benchmark"), cwd=cwd, stdin=slave,
                                stdout=slave, stderr=slave, start_new_session=True)
        drain(10, b"full startup help" if command[0] == PI else b"Ask Pi")
        drain(2)
        values = snapshot("idle")
        for number in range(1, TURNS + 1):
            server.reply = f"result-{number:02d} = 4"
            os.write(master, f"Solve 2 + 2, round {number:02d}\r".encode())
            drain(10, server.reply.encode())
            drain(0.1)  # Let the UI finish the turn before submitting the next prompt.
        drain(1)
        values.update(snapshot(f"after_{TURNS}"))
        os.write(master, b"\x04")
        # Pi redraws the transcript on exit. Keep draining a potentially full PTY.
        deadline = time.monotonic() + 5
        while proc.poll() is None and time.monotonic() < deadline:
            if select.select([master], [], [], 0.05)[0]:
                os.read(master, 65536)
        if proc.poll() != 0:
            raise RuntimeError(f"{command[0].name} did not exit cleanly")
        return values
    finally:
        server.reply = "4"
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        os.close(master)
        os.close(slave)


def run(binary, version, server, tui):
    with tempfile.TemporaryDirectory() as tmp:
        env = environment(Path(tmp), server)
        cwd = Path(tmp) / "project"
        cwd.mkdir()
        command = [binary, *(PI_ARGS if binary == PI else []), *COMMON]
        if tui:
            return terminal(command, env, cwd, server)
        version_ms, version_rss = timed([binary, "--version"], env, cwd, version)
        turn_ms, turn_rss = timed([*command, "-p", "Solve 2 + 2"], env, cwd, "4")
        return {"version_ms": version_ms, "version_maxrss_mib": version_rss,
                "offline_ms": turn_ms, "offline_maxrss_mib": turn_rss}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=7, help="Samples per program after one warm-up")
    parser.add_argument("--tui", action="store_true", help="Also compare interactive memory")
    parser.add_argument("--json", action="store_true", help="Print all measured samples as JSON")
    args = parser.parse_args()
    if sys.platform != "darwin" or args.runs < 1:
        parser.error("Use macOS and a positive number of runs.")
    for path in (BLOOD, PI, FIXTURE):
        if not path.is_file() or not os.access(path, os.X_OK):
            parser.error(f"Missing executable {path}. See docs/benchmarks.md.")
    binaries = [PI, BLOOD]
    if BLOOD.name == PI.name:
        parser.error("Use a distinct filename for the Pi Blood executable.")
    samples = {b.name: [{} for _ in range(args.runs)] for b in binaries}
    with ThreadingHTTPServer(("127.0.0.1", 0), Model) as server:
        server.case = "text"
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                env = environment(Path(tmp), server)
                versions = {b.name: subprocess.check_output([b, "--version"], text=True, cwd=tmp,
                            env=env, timeout=15).strip() for b in binaries}
            if versions[PI.name] != "1.12.0" or not versions[BLOOD.name].startswith("pi-blood "):
                parser.error("Expected Pi 1.12.0 and a Pi Blood executable.")
            # Keep the CLI timings independent of the multi-second terminal idle periods.
            for tui in ([False, True] if args.tui else [False]):
                for index in range(args.runs + 1):
                    for binary in binaries if index % 2 == 0 else reversed(binaries):
                        values = run(binary, versions[binary.name], server, tui)
                        if index:
                            samples[binary.name][index - 1].update(values)
        finally:
            server.shutdown()
    sizes = {PI.name: sum(f.stat().st_size for f in PI.resolve().parent.rglob("*.js")),
             BLOOD.name: BLOOD.stat().st_size}
    if args.json:
        print(json.dumps({"macos": platform.mac_ver()[0], "architecture": platform.machine(),
                          "cpu": subprocess.check_output(["sysctl", "-n", "machdep.cpu.brand_string"],
                                                         text=True).strip(),
                          "memory_bytes": int(subprocess.check_output(["sysctl", "-n", "hw.memsize"])),
                          "node": subprocess.check_output(["node", "--version"], text=True).strip(),
                          "python": platform.python_version(), "versions": versions,
                          "pi_blood_sha256": hashlib.sha256(BLOOD.read_bytes()).hexdigest(),
                          "artifact_bytes": sizes, "samples": samples}, indent=2))
        return
    print(f"Medians of {args.runs} runs after one warm-up")
    for name, rows in samples.items():
        print(f"{name} ({versions[name]}), {sizes[name]:,} artifact bytes")
        for key in rows[0]:
            values = [r[key] for r in rows]
            print(f"  {key:24} {median(values):8.2f}  [{min(values):.2f}, {max(values):.2f}]")


if __name__ == "__main__":
    main()

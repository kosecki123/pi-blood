"""Sample the TUI and its descendants on macOS. --live makes one ChatGPT request."""
import argparse
import ctypes as C
import fcntl
import os
from pathlib import Path
import select
import struct
import subprocess
import sys
import tempfile
import termios
import time

ROOT = Path(__file__).resolve().parents[1]


class Usage(C.Structure):
    # rusage_info_v0 in the macOS SDK's sys/resource.h
    _fields_ = [("uuid", C.c_uint8 * 16)] + [
        (name, C.c_uint64) for name in ("user", "system", "idle_wakeups", "interrupts", "pageins",
                                       "wired", "rss", "footprint", "start", "exit")]


def measure(pid, lib):
    data = Usage()
    if lib.proc_pid_rusage(pid, 0, C.byref(data)) != 0:
        return {}  # A helper may have exited during the sample.
    rows = {pid: (data.rss, data.footprint)}
    children = (C.c_int * 128)()
    count = lib.proc_listchildpids(pid, C.byref(children), C.sizeof(children))
    if count < 0 or count >= len(children):
        raise RuntimeError("Could not enumerate child processes reliably")
    for child in children[:count]:
        rows.update(measure(child, lib))
    return rows


def show(label, pid, rows):
    total = sum(rss for rss, _ in rows.values())
    footprint = sum(foot for _, foot in rows.values())
    print(f"{label:15} {rows[pid][0]/2**20:8.2f} {(total-rows[pid][0])/2**20:12.2f}"
          f" {total/2**20:10.2f} {footprint/2**20:14.2f}")


def probe(tmp, live):
    lib = C.CDLL("/usr/lib/libproc.dylib")
    env = {k: os.environ[k] for k in ("HOME", "PATH", "TMPDIR", "USER", "LANG", "CODEX_HOME")
           if k in os.environ}
    env.update(TERM="xterm-256color", PI_BLOOD_HOME=str(tmp / "state"))
    (tmp / "demo.txt").write_text("river-blue-81\n")
    master, slave = os.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 30, 100, 0, 0))
    binary = os.environ.get("PI_BLOOD_TEST_BINARY", str(ROOT / "bin/pi-blood"))
    proc = subprocess.Popen([binary, "--no-session", "--read-only", "--timeout", "60"],
                            env=env, cwd=tmp, stdin=slave, stdout=slave, stderr=slave,
                            start_new_session=True)

    def sample(duration, until=None):
        deadline = time.monotonic() + duration
        peak = {}
        peak_total = 0
        wire = bytearray()
        while time.monotonic() < deadline:
            if select.select([master], [], [], 0.01)[0]:
                wire.extend(os.read(master, 65536))
            if proc.poll() is not None or b"Stopped" in wire:
                raise RuntimeError("Session stopped early. Check pi-blood status.")
            current = measure(proc.pid, lib)
            total = sum(rss for rss, _ in current.values())
            if total > peak_total:
                peak, peak_total = current, total
            if until and until in wire:
                break
        if proc.pid not in current or (until and until not in wire):
            raise RuntimeError("Could not complete the memory sample")
        return current, peak, wire

    try:
        print("MiB              app RSS   helper RSS  total RSS  mac footprint")
        idle, _, wire = sample(1.2)
        if b"Ask Pi" not in wire or len(idle) != 1:
            raise RuntimeError("The terminal did not reach idle")
        show("Idle", proc.pid, idle)
        if live:
            os.write(master, b"Use read to read demo.txt. Respond only with its contents.\r")
            _, peak, wire = sample(65, b"Ready")
            if b"river-blue-81" not in wire or len(peak) < 2:
                raise RuntimeError("Missing test content or Codex sample")
            show("Peak total RSS", proc.pid, peak)
            after, _, _ = sample(1)
            show("After reply", proc.pid, after)
        os.write(master, b"\x04")
        proc.wait(3)
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        os.close(master)
        os.close(slave)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Read a synthetic file using ChatGPT")
    args = parser.parse_args()
    if sys.platform != "darwin":
        parser.error("This probe uses macOS libproc.")
    with tempfile.TemporaryDirectory() as directory:
        probe(Path(directory), args.live)

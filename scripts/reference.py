"""Capture behavior of pi 1.12.0 with a loopback-only, scripted SSE model."""
import json
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = Path(__file__).resolve().parents[1]
PI = ROOT / ".local/reference/node_modules/.bin/pi"
ready = threading.Event()


class Model(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.server.case == "error":
            self.send_response(400)
            self.end_headers()
            self.wfile.write(b'{"error":{"message":"demo failure"}}')
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        ready.set()
        if self.server.case == "cancel":
            time.sleep(8)
            return
        tool = self.server.case == "tool" and not any(
            m["role"] == "tool" for m in req["messages"])
        delta = {"role": "assistant"}
        if tool:
            delta["tool_calls"] = [{"index": 0, "type": "function", "id": "call_one",
                "function": {"name": "read", "arguments": '{"path":"demo.txt"}'}}]
        else:
            delta["content"] = getattr(self.server, "reply", "4")
        for d, finish in [(delta, None), ({}, "tool_calls" if tool else "stop")]:
            payload = {"id": "model1", "model": "test", "created": 1,
                       "object": "chat.completion.chunk",
                       "choices": [{"index": 0, "delta": d, "finish_reason": finish}]}
            self.wfile.write(("data: " + json.dumps(payload) + "\n\n").encode())
        self.wfile.write(b"data: [DONE]\n\n")


def capture():
    assert subprocess.check_output([PI, "--version"], text=True).strip() == "1.12.0"
    out = {}
    with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(("127.0.0.1", 0), Model) as srv:
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        d = Path(tmp)
        agent = d / "agent"
        agent.mkdir()
        (d / "demo.txt").write_text("4\n")
        (agent / "models.json").write_text(json.dumps({"providers": {"fixture": {
            "api": "openai-completions", "baseUrl": f"http://127.0.0.1:{srv.server_port}/v1",
            "apiKey": "fixture", "models": [{"id": "test", "contextWindow": 32768}]}}}))
        env = {"PATH": os.environ["PATH"], "HOME": tmp, "PI_OFFLINE": "1",
               "PI_CODING_AGENT_DIR": str(agent)}
        for case in ("text", "tool", "error", "cancel"):
            srv.case = case
            ready.clear()
            proc = subprocess.Popen([PI, "--mode", "json", "--model", "fixture/test", "--no-session",
                                    "--tools", "read", "-ne", "-ns", "-nc", "-np", "--no-mcp",
                                    "--no-approve", "Solve 2 + 2"], cwd=d, env=env,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            if case == "cancel" and ready.wait(5):
                proc.send_signal(signal.SIGINT)
            stdout, stderr = proc.communicate(timeout=20)
            if stderr:
                print(stderr[:400])
            events = []
            for line in stdout.split("\n"):
                if not line:
                    continue
                e = json.loads(line)
                msg = e.get("message", {})
                delta = e.get("assistantMessageEvent", {})
                row = {"type": e["type"]}
                if "role" in msg:
                    row["role"] = msg["role"]
                if "toolName" in e:
                    row["toolName"] = e["toolName"]
                if "delta" in delta:
                    row["delta"] = delta["delta"]
                if "stopReason" in msg:
                    row["stopReason"] = msg["stopReason"]
                events.append(row)
            print(case, proc.returncode, [i["type"] for i in events])
            out[case] = {"exit": proc.returncode, "events": events}
        srv.shutdown()
    assert any(e.get("delta") == "4" for e in out["text"]["events"])
    assert any(e.get("toolName") == "read" for e in out["tool"]["events"])
    (ROOT / "tests/reference.json").write_text(json.dumps(out, indent=2) + "\n")


if __name__ == "__main__":
    capture()

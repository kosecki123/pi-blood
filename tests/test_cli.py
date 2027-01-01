import json
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import time
import unittest

TESTS = Path(__file__).resolve().parent
BIN = Path(os.environ.get("PI_BLOOD_TEST_BINARY",TESTS.parent / "bin/pi-blood")).resolve()


class Sandbox(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.cwd = self.base / "repo"
        self.cwd.mkdir()
        self.state = self.base / "state"
        self.trace = self.base / "trace"
        self.env = {"HOME":str(self.base),"PATH":str(TESTS)+":"+os.environ["PATH"],
                    "PI_BLOOD_HOME":str(self.state),"TRACE_FILE":str(self.trace),
                    "LANG":"en_US.UTF-8","TERM":"xterm-256color","OPENAI_API_KEY":"ignored",
                    "CODEX_API_KEY":"ignored","OPENAI_BASE_URL":"ignored"}

    def call(self,*args,case="text",code=0,piped="",calls=None):
        env=dict(self.env,CASE=case,CALLS=json.dumps(calls))
        p=subprocess.run([BIN,*args],cwd=self.cwd,env=env,capture_output=True,
                         text=True,input=piped,timeout=10)
        self.assertEqual(p.returncode,code,(p.stdout[-600:],p.stderr))
        return p

    def rows(self):
        return [json.loads(r) for r in self.trace.read_text().splitlines()] if self.trace.exists() else []

    def fixture(self):
        (self.cwd/"check.py").write_text("from add import add\nassert add(2,3)==5\nprint('green')\n")
        (self.cwd/"add.py").write_text("def add(a,b):\n    return a - b\n")


class Cli(Sandbox):
    def test_actions(self):
        self.assertIn("Usage".lower(),self.call("--help").stdout.lower())
        self.assertIn("pi-blood",self.call("--version").stdout)
        self.assertIn("ChatGPT",self.call("status").stdout)
        self.assertIn("fixture",self.call("models").stdout)
        self.assertIn("login",self.call("login").stdout)
        self.assertIn("logout",self.call("logout").stdout)
        for bad in [[],["--no-session","--continue"],["--model"],["--mode","wat"],
                    ["--tools","bash"],["--max-turns","0"],["--read-only","--allow-shell"]]:
            self.call(*bad,code=2)

    def test_plain(self):
        p=self.call("-p","Solve this",piped="2 + 2")
        self.assertEqual((p.stdout,p.stderr),("4\n",""))
        self.assertEqual(self.call("say",piped="żółć",case="echo").stdout,"say\nżółć\n")
        self.assertEqual(self.call("hi",case="unicode").stdout,"Cześć 🩸\n")

    def test_offline_and_auth_errors(self):
        for case in ("key","invalid","disconnect","wrong","error","limit"):
            p=self.call("-p","hi",case=case,code=1)
            self.assertFalse(p.stdout)
            self.assertTrue(p.stderr)
        self.call("--model","invalid","hi",code=1)
        self.call("--thinking","invalid","hi",code=1)
        self.assertNotIn("ignored",self.trace.read_text())

    def test_protocol_failures_do_not_run_stale_tools_or_claim_success(self):
        for case in ("bad-envelope","stale-turn","comment-only"):
            self.assertFalse(self.call("-p","do",case=case,code=1).stdout)
        self.assertFalse((self.cwd/"unexpected").exists())

    def test_pi_reference(self):
        (self.cwd/"demo.txt").write_text("4\n")
        reference=json.loads((TESTS/"reference.json").read_text())
        for case in ("text","tool","error"):
            p=self.call("--mode","json","Solve 2 + 2",case=case,code=int(case=="error"))
            rows=[json.loads(l) for l in p.stdout.splitlines()]
            ref=reference[case]["events"]
            self.assertEqual([r["type"] for r in rows],[r["type"] for r in ref],case)
            for r,expected in zip(rows,ref):
                for key in ("role","stopReason"):
                    if key in expected:self.assertEqual(r["message"][key],expected[key])
                if "delta" in expected:
                    self.assertEqual(r["assistantMessageEvent"]["delta"],expected["delta"])
                if "toolName" in expected:self.assertEqual(r["toolName"],expected["toolName"])

    def test_coding_loop(self):
        self.fixture()
        check=(self.cwd/"check.py").read_bytes()
        p=self.call("--mode","json","--allow-shell","fix",case="fix")
        rows=[json.loads(l) for l in p.stdout.splitlines()]
        self.assertEqual([r["isError"] for r in rows if r["type"]=="tool_execution_end"],
                         [True,False,False,False])
        self.assertIn("green",p.stdout)
        self.assertIn("a + b",(self.cwd/"add.py").read_text())
        self.assertEqual(check,(self.cwd/"check.py").read_bytes())
        self.assertEqual(set(os.listdir(self.cwd)),{"add.py","check.py"})
        self.assertEqual(self.call("--continue","what changed",case="resume").stdout,"remembered\n")

    def test_unsuccessful_edit(self):
        self.fixture()
        path=self.cwd/"add.py"
        original=path.read_bytes()
        self.assertEqual(self.call("--allow-shell","fix",case="stale").stdout,"failed\n")
        self.assertEqual(path.read_bytes(),original)

    def test_file_policy(self):
        outside=self.base/"outside"
        outside.write_text("unchanged")
        (self.cwd/"escape").symlink_to(self.base)
        (self.cwd/"link").symlink_to(outside)
        attempts=[["write",{"path":p,"content":"x"}] for p in
                  ("../outside","escape/outside","link",str(outside),".git/config")]
        attempts += [["read",{"path":"link"}],["bash",{"command":"touch shell"}],
                     ["unknown",{}],["edit",[]]]
        p=self.call("--mode","json","do",case="custom",calls=attempts)
        self.assertEqual(p.stdout.count('"type":"tool_execution_end"'),len(attempts))
        self.assertTrue(all(r["isError"] for r in map(json.loads,p.stdout.splitlines())
                            if r["type"]=="tool_execution_end"))
        self.assertEqual(outside.read_text(),"unchanged")
        self.assertFalse((self.cwd/"shell").exists())
        self.call("--read-only","do",case="custom",calls=[["write",{"path":"no","content":"a"}]])
        self.assertFalse((self.cwd/"no").exists())

    def test_write_read_crlf(self):
        steps=[["write",{"path":"d/a","content":"1\r\n2\r\n3\r\n"}],
               ["edit",{"path":"d/a","oldText":"2\n3","newText":"b\nc"}],
               ["read",{"path":"d/a","offset":2,"limit":1}]]
        self.call("do",case="custom",calls=steps)
        self.assertEqual((self.cwd/"d/a").read_bytes(),b"1\r\nb\r\nc\r\n")
        self.assertIn("More lines at offset 3",self.trace.read_text())

    def test_duplicate_and_limits(self):
        self.call("--allow-shell","do",case="duplicate",code=1)
        self.assertEqual((self.cwd/"ran.txt").read_text(),"ran\n")
        self.call("--max-turns","1","do",case="custom",code=1,calls=[["ls",{"path":"."}]]*2)
        self.call("--timeout","1","do",case="cancel",code=124)

    def test_process_output_and_timeout(self):
        cmd="yes a | head -c 90000; yes b | head -c 120000 >&2; exit 3"
        p=self.call("--allow-shell","--mode","json","do",case="custom",
                    calls=[["bash",{"command":cmd}],["bash",{"command":"sleep 10","timeout":1}]])
        self.assertIn("exit 3",p.stdout)
        self.assertIn("output truncated",p.stdout)
        self.assertIn("exit 124",p.stdout)

    def test_cancel_process_group(self):
        env=dict(self.env,CASE="custom",CALLS=json.dumps([["bash",{"command":"sleep 15 & echo $! > child; wait"}]]))
        p=subprocess.Popen([BIN,"--allow-shell","--mode","json","do"],env=env,cwd=self.cwd,
                           stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try:
            for _ in range(100):
                if (self.cwd/"child").exists():break
                time.sleep(.03)
            pid=int((self.cwd/"child").read_text())
            p.send_signal(signal.SIGINT)
            stdout,stderr=p.communicate(timeout=3)
            self.assertEqual(p.returncode,130,stderr)
            self.assertTrue(json.loads(stdout.splitlines()[-1])["aborted"])
            time.sleep(.2)
            with self.assertRaises(ProcessLookupError):os.kill(pid,0)
            self.assertIn("Interrupted",next(self.state.rglob("*.jsonl")).read_text())
        finally:
            if p.poll() is None:p.kill();p.wait()

    def test_persistence_and_isolation(self):
        self.call("--no-session","no")
        self.assertFalse(self.state.exists())
        self.call("saved")
        id=self.call("sessions").stdout.split()[0]
        path=next(self.state.rglob("*.jsonl"))
        with path.open("a") as f:f.write('{"bad"')
        p=self.call("--resume",id[:10],"recall",case="echo")
        self.assertIn("truncated",p.stderr)
        self.assertIn("saved",p.stdout)
        for r in path.read_text().splitlines():json.loads(r)
        self.cwd=self.base
        self.assertFalse(self.call("sessions").stdout)
        self.call("-c","q",code=2)

    def test_trust_and_overrides(self):
        (self.cwd/".git").mkdir()
        (self.cwd/"AGENTS.md").write_text("parent directive")
        self.cwd=self.cwd/"nested";self.cwd.mkdir()
        (self.cwd/"AGENTS.md").write_text("child directive")
        (self.cwd/".pi-blood.json").write_text('{"model":"second","effort":"high"}')
        self.call("hi")
        self.assertNotIn("directive",self.trace.read_text())
        self.call("--trust","--model","fixture","hi")
        p=[r["params"] for r in self.rows() if r.get("method")=="thread/start"][-1]
        self.assertLess(p["baseInstructions"].index("parent directive"),p["baseInstructions"].index("child directive"))
        self.assertEqual(p["model"],"fixture")
        self.assertEqual([r["params"].get("effort") for r in self.rows() if r.get("method")=="turn/start"][-1:],
                         ["high"])

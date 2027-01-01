import json
import os
import select
import subprocess
import time
from test_cli import BIN,Sandbox


class Client:
    def __init__(self,owner,case,*args):
        self.p = subprocess.Popen([BIN,"--mode","rpc",*args],env=dict(owner.env,CASE=case),cwd=owner.cwd,
                                  stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        self.unread=b""
        self.events=[]
        self.n=0
        owner.addCleanup(self.close)

    def close(self):
        if self.p.poll() is None:
            self.p.stdin.close()
            try:self.p.wait(2)
            except subprocess.TimeoutExpired:self.p.kill();self.p.wait(2)
        self.p.stdout.close()
        self.p.stdin.close()
        self.p.stderr.close()

    def read(self):
        while b"\n" not in self.unread:
            assert select.select([self.p.stdout],[],[],4)[0],"Timeout waiting for RPC reply"
            part=os.read(self.p.stdout.fileno(),65536)
            if not part:raise AssertionError(self.p.stderr.read())
            self.unread+=part
        raw,self.unread=self.unread.split(b"\n",1)
        return json.loads(raw)

    def send(self,action,**kw):
        self.n+=1
        msg=dict(id=str(self.n),type=action,**kw)
        self.p.stdin.write((json.dumps(msg)+"\n").encode())
        self.p.stdin.flush()
        return str(self.n)

    def wait(self,key,value):
        until=time.monotonic()+8
        while time.monotonic()<until:
            row=self.read()
            if row.get(key)==value:return row
            self.events.append(row)
        raise AssertionError((key,value))

    def call(self,action,ok=True,**kw):
        r=self.wait("id",self.send(action,**kw))
        assert r["type"]=="response" and r["success"]==ok,r
        return r.get("data") if ok else r["error"]


class Rpc(Sandbox):
    def test_rpc_session(self):
        self.fixture()
        c=Client(self,"fix","--allow-shell")
        self.assertEqual(c.call("prompt",message="fix")["disposition"],"started")
        self.assertTrue(c.call("get_state")["isStreaming"])
        self.assertFalse(c.wait("type","agent_settled")["aborted"])
        self.assertEqual(c.call("get_last_assistant_text")["text"],"verified")
        self.assertIn("a + b",(self.cwd/"add.py").read_text())
        self.assertEqual(sum(e["type"]=="tool_execution_end" for e in c.events),4)
        c.call("set_session_name",name="demo")
        state=c.call("get_state")
        self.assertEqual(state["sessionName"],"demo")
        entries=c.call("get_entries")
        self.assertEqual(len(entries["entries"]),6)
        self.assertEqual(c.call("get_session_stats")["toolResults"],4)
        tree=c.call("get_tree")
        self.assertEqual(tree["tree"][0]["entry"]["id"],entries["entries"][0]["id"])
        self.assertEqual(tree["tree"][0]["children"][0]["entry"]["message"]["role"],"toolResult")
        self.assertEqual(c.call("get_entries",since=entries["leafId"])["entries"],[])
        c.call("get_entries",since="invalid",ok=False)
        orig=entries["entries"][0]["id"]
        self.assertEqual(c.call("fork",entryId=orig)["text"],"fix")
        c.call("new_session")
        c.call("switch_session",sessionPath=state["sessionFile"])
        self.assertEqual(c.call("get_state")["sessionId"],state["sessionId"])
        self.assertEqual(len(c.call("get_messages")["messages"]),6)
        c.call("clone")
        c.call("compact")
        c.call("export_html",outputPath="test.html")
        self.assertIn("verified",(self.cwd/"test.html").read_text())
        c.call("shutdown")
        self.assertEqual(c.p.wait(3),0)

    def test_abort_queue(self):
        c=Client(self,"cancel","--no-session")
        c.call("prompt",message="wait")
        c.call("prompt",message="busy",ok=False)
        c.call("follow_up",message="next")
        self.assertEqual(c.call("clear_queue")["followUp"],["next"])
        c.call("abort")
        self.assertTrue(c.wait("type","agent_settled")["aborted"])
        self.assertFalse(c.call("get_state")["isStreaming"])
        c.call("bash",command="echo denied",ok=False)
        c.call("bogus",ok=False)
        self.assertFalse(self.state.exists())

    def test_steer(self):
        c=Client(self,"delay")
        c.call("prompt",message="start")
        c.call("steer",message="change")
        c.call("follow_up",message="follow")
        c.wait("type","agent_settled")
        c.wait("type","agent_settled")
        self.assertEqual(c.call("get_last_assistant_text")["text"],"followed")

    def test_models(self):
        c=Client(self,"text")
        self.assertEqual(len(c.call("get_available_models")["models"]),2)
        c.call("set_model",provider="other",modelId="fixture",ok=False)
        c.call("set_model",provider="openai-codex",modelId="second")
        c.call("set_thinking_level",level="high")
        self.assertIn("high",c.call("get_available_thinking_levels")["levels"])
        self.assertEqual(c.call("get_state")["model"]["id"],"second")
        self.assertEqual(c.call("cycle_model")["model"]["id"],"fixture")

    def test_bash(self):
        c=Client(self,"text","--allow-shell")
        self.assertEqual(c.call("bash",command="exit 9")["exitCode"],9)
        id=c.send("bash",command="sleep 10")
        c.call("abort_bash")
        self.assertTrue(c.wait("id",id)["data"]["cancelled"])
        c.call("shutdown")

    def test_modes_and_retry(self):
        c=Client(self,"disconnect")
        c.call("set_auto_retry",enabled=True)
        c.call("set_auto_compaction",enabled=False)
        c.call("set_steering_mode",mode="all")
        c.call("set_follow_up_mode",mode="all")
        state=c.call("get_state")
        self.assertEqual(state["steeringMode"],"all")
        self.assertEqual(state["followUpMode"],"all")
        self.assertFalse(state["autoCompactionEnabled"])
        c.call("prompt",message="wait")
        c.wait("type","auto_retry_start")
        c.call("abort_retry")
        self.assertTrue(c.wait("type","agent_settled")["aborted"])
        self.assertEqual(sum(r.get("method")=="turn/start" for r in self.rows()),1)

    def test_disconnect_after_tool_never_retries(self):
        c=Client(self,"tool-drop","--allow-shell")
        c.call("set_auto_retry",enabled=True)
        c.call("prompt",message="do")
        c.wait("type","agent_settled")
        self.assertNotIn("auto_retry_start",[r["type"] for r in c.events])
        self.assertEqual((self.cwd/"once.txt").read_text(),"once\n")
        self.assertEqual(sum(r.get("method")=="turn/start" for r in self.rows()),1)

    def test_bad_input(self):
        p=self.call("--mode","rpc",piped='bad\n{"id":"x","type":"get_state"}')
        results=[json.loads(l) for l in p.stdout.splitlines()]
        self.assertFalse(results[0]["success"])
        self.assertEqual(results[1]["id"],"x")

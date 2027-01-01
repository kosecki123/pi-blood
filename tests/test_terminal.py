import errno
import fcntl
import json
import os
import select
import signal
import struct
import subprocess
import termios
import time
from test_cli import Sandbox, BIN


class Terminal:
    """Pseudo-terminal with inspectable output and saved termios."""
    def __init__(self, owner, case, args, env):
        self.fd,self.slave = os.openpty()
        self.resize(100,30)
        self.original = termios.tcgetattr(self.slave)
        self.wire = b""
        self.p = subprocess.Popen([BIN,*args],stdin=self.slave,stdout=self.slave,stderr=self.slave,
                                  start_new_session=True,env=dict(owner.env,CASE=case,**env),cwd=owner.cwd)
        owner.addCleanup(self.close)
        self.expect("Ask Pi")

    def resize(self,x,y):
        fcntl.ioctl(self.slave,termios.TIOCSWINSZ,struct.pack('HHHH',y,x,0,0))

    def close(self):
        if self.p.poll() is None:
            os.write(self.fd,b"\x03\x03\x03")
            try:self.p.wait(1)
            except subprocess.TimeoutExpired:self.p.kill();self.p.wait(2)
        os.close(self.slave)
        os.close(self.fd)

    def send(self,s):
        self.wire=b""
        os.write(self.fd,s.encode() if isinstance(s,str) else s)

    def read(self,delay=.2):
        until=time.monotonic()+delay
        while time.monotonic()<until:
            if not select.select([self.fd],[],[],max(0,until-time.monotonic()))[0]:break
            try:
                data=os.read(self.fd,65536)
                if not data:break
                self.wire+=data
            except OSError as e:
                if e.errno!=errno.EIO:raise
                break
        return self.wire.decode(errors="replace")

    def expect(self,what,timeout=4):
        until=time.monotonic()+timeout
        while time.monotonic()<until:
            data=self.read(.035)
            if what in data:return data
            if self.p.poll() is not None:break
        raise AssertionError(f"missing {what!r}, exit={self.p.poll()}, tail={self.wire[-550:]!r}")

    def exit(self):
        self.send(b"\x04")
        self.expect("\x1b[?2004l")
        assert self.p.wait(3)==0
        assert termios.tcgetattr(self.slave)==self.original


class TerminalTests(Sandbox):
    def open(self,case="text",*args,**env):
        return Terminal(self,case,args,env)

    def test_resize_paste_undo_and_exit(self):
        t=self.open("echo")
        self.assertIn("\x1b[?1049h",t.read())
        t.send("\x1b[200~first\r\nsecond\x1b[201~")
        t.expect("second")
        self.assertFalse(self.trace.exists())
        t.send("\x7f\x1f")
        t.resize(28,10)
        t.expect("first")
        t.resize(9,5)
        t.expect("Resize")
        t.resize(90,24)
        t.expect("second")
        t.send("\r")
        t.expect("Ready")
        t.exit()
        self.assertEqual([r["params"]["input"][0]["text"] for r in self.rows() if r.get("method")=="turn/start"],
                         ["first\nsecond"])

    def test_regular_and_terminal_injection(self):
        t=self.open("evil","--tui-mode","regular")
        self.assertNotIn("\x1b[?1049h",t.read())
        t.send("test\r")
        out=t.expect("Ready")
        self.assertIn("untrusted",out)
        self.assertNotIn("\x1b]52;",out)
        self.assertNotIn("\x1b[2J",out)
        t.exit()

    def test_tui_coding_loop(self):
        self.fixture()
        t=self.open("fix","--allow-shell")
        t.send("fix it\r")
        t.expect("Working")
        t.resize(75,22)
        t.expect("verified")
        t.send("again\r")
        t.expect("Ready")
        t.exit()
        self.assertIn("a + b",(self.cwd/"add.py").read_text())
        sessions=list(self.state.rglob("*.jsonl"))
        self.assertEqual(len(sessions),1)
        self.assertEqual(sum(json.loads(r).get("role")=="user" for r in sessions[0].read_text().splitlines()),2)

    def test_cancel_and_restore(self):
        t=self.open("cancel")
        t.send("wait\r")
        t.expect("Working")
        t.send("later\x1b\r")
        t.expect("queued")
        t.send("\x1b")
        t.expect("later")
        t.send("\x03")
        t.expect("again")
        t.exit()

    def test_steer_and_follow(self):
        t=self.open("delay")
        t.send("start\r")
        t.expect("Working")
        t.send("adjust\r")
        t.expect("queued")
        t.send("follow\x1b\r")
        t.expect("followed")
        t.exit()
        methods=[r.get("method") for r in self.rows()]
        self.assertEqual(methods.count("turn/start"),2)
        self.assertEqual(methods.count("turn/steer"),1)

    def test_editor_and_suspend(self):
        editor=self.base/"myeditor"
        editor.write_text('#!/bin/sh\nprintf "edited" > "$1"\n')
        editor.chmod(0o755)
        t=self.open("echo",EDITOR=str(editor))
        t.send("\x07")
        t.expect("edited")
        t.send("\x1a")
        t.expect("\x1b[?1049l")
        self.assertEqual(termios.tcgetattr(t.slave),t.original)
        os.kill(t.p.pid,signal.SIGCONT)
        t.expect("\x1b[?1049h")
        t.send("\r")
        t.expect("Ready")
        t.exit()
    def test_model_effort_and_scope(self):
        t=self.open()
        t.send("\x0c")
        t.expect("second")
        t.send("sec\r")
        t.expect("Model · second")
        t.send("\x1b[Z")
        t.expect("Reasoning · high")
        t.send("/scoped-models\r")
        t.expect("Model cycle")
        t.send(" \x13")
        t.expect("cycle saved")
        t.send("\x10")
        t.expect("Model · fixture")
        t.send("go\r")
        t.expect("Ready")
        t.exit()
        self.assertEqual(json.loads((self.state/"settings.json").read_text())["scope"],["fixture"])
        self.assertEqual(next(r for r in self.rows() if r.get("method")=="turn/start")["params"]["effort"],"high")

    def test_paths_and_drafts(self):
        (self.cwd/"dir").mkdir()
        (self.cwd/"dir"/"two words.txt").write_text("text")
        t=self.open("echo")
        t.send("review @two")
        t.expect("dir/two words.txt")
        t.send("\t")
        t.expect("review dir/two words.txt")
        t.send("\r")
        t.expect("Ready")
        t.send("draft @missing")
        t.expect("draft @missing")
        t.send("\x03\x04")
        t.expect("\x1b[?1049l")
        self.assertEqual(next(r["params"]["input"][0]["text"] for r in self.rows()
                              if r.get("method")=="turn/start").strip(),"review dir/two words.txt")

    def test_commands_privacy(self):
        t=self.open("echo","--allow-shell")
        t.send("!echo include-me\r")
        t.expect("Command finished")
        t.send("!!echo local-only\r")
        t.expect("local-only")
        t.read(.2)
        t.send("next\r")
        t.expect("Ready")
        t.exit()
        history=next(self.state.rglob("*.jsonl")).read_text()
        for data in (history,self.trace.read_text()):
            self.assertIn("include-me",data)
            self.assertNotIn("local-only",data)

    def test_sessions(self):
        t=self.open()
        t.send("original\r")
        t.expect("Ready")
        t.send("/name Root test\r")
        t.expect("Named")
        t.send("/clone\r")
        t.expect("Fork · Root test")
        t.send("/name copy\r")
        t.expect("Named")
        t.send("/fork\r")
        t.expect("Fork ")
        t.send("\r")
        t.expect("original")
        t.send("\x15different\r")
        t.expect("Ready")
        t.send("/tree\r")
        t.expect("Tree ")
        t.send("\x15")
        t.read(.2)
        t.send("\r")
        t.expect("Branch selected")
        t.send("branch\r")
        t.expect("Ready")
        t.send("/compact focus\r")
        t.expect("Checkpoint")
        t.send("/resume\r")
        t.expect("Root test")
        t.send("Root test\r")
        t.expect("Session · Root test")
        t.exit()
        files=list(self.state.rglob("*.jsonl"))
        self.assertEqual(len(files),3)
        for f in files:
            records=[json.loads(r) for r in f.read_text().splitlines()]
            if records[0]["name"]=="Root test":
                self.assertEqual(len(records),3)
            if "branch" in f.read_text():
                self.assertIn("summary",f.read_text())
                self.assertEqual(records[2]["parent"],records[3]["parent"])

    def test_import_export_and_debug(self):
        t=self.open("echo")
        t.send("<script>unsafe</script>\r")
        t.expect("Ready")
        t.send("/export saved.html\r")
        t.expect("Saved saved.html")
        html=(self.cwd/"saved.html").read_text()
        self.assertNotIn("<script>",html)
        self.assertIn("&lt;script&gt;",html)
        t.send("/export saved.jsonl\r")
        t.expect("Saved saved.jsonl")
        source=self.cwd/"saved.jsonl"
        original=source.read_bytes()
        t.send("/new\r")
        t.expect("New session")
        t.send("/import saved.jsonl\r")
        t.expect("Imported")
        self.assertEqual(source.read_bytes(),original)
        t.send("/debug\r")
        t.expect("Local diagnostic")
        self.assertNotIn("unsafe",next((self.state/"diagnostics").glob("*")).read_text())
        t.exit()

    def test_upstream_import(self):
        src=self.cwd/"pi.jsonl"
        src.write_text("\n".join(json.dumps(r) for r in [
            dict(type="session",version=3,cwd="/other",id="old"),
            dict(type="message",id="a",parentId=None,message=dict(role="user",content="old request")),
            dict(type="message",id="b",parentId="a",message=dict(role="assistant",content=[
                dict(type="toolCall",id="c",name="bash",arguments={"command":"touch bad"})])),
            dict(type="message",id="c",parentId="b",message=dict(role="toolResult",toolCallId="c",
                toolName="bash",content=[dict(type="text",text="old result")]))])+"\n")
        original=src.read_bytes()
        t=self.open("echo")
        t.send("/import pi.jsonl\r")
        t.expect("Imported")
        t.send("continue\r")
        t.expect("Ready")
        t.exit()
        self.assertFalse((self.cwd/"bad").exists())
        self.assertEqual(src.read_bytes(),original)
        self.assertIn("old result",self.trace.read_text())

    def stub(self,name,source):
        path=self.base/name
        path.write_text("#!/bin/sh\n"+source+"\n")
        path.chmod(0o755)
        self.env["PATH"]=str(self.base)+":"+self.env["PATH"]

    def test_share_requires_review_and_confirmation(self):
        self.stub("gh",'test "$1" = gist || exit 2; cat > shared.txt; echo https://example.invalid/demo')
        t=self.open()
        t.send("something to review\r")
        t.expect("Ready")
        t.send("/share\r")
        t.expect("Confirm")
        t.send("\r")
        t.expect("Cancelled")
        self.assertFalse((self.cwd/"shared.txt").exists())
        t.send("/share\r")
        t.expect("Confirm")
        t.send("\x1b[B\r")
        t.expect("https://example.invalid/demo")
        self.assertIn("something to review",(self.cwd/"shared.txt").read_text())
        t.exit()

    def test_clipboard_and_images(self):
        self.stub("pbcopy","cat > clipboard.txt")
        self.stub("osascript","echo '«data PNGf89504E470D0A1A0A0000000D»'")
        t=self.open()
        t.send("hi\r")
        t.expect("Ready")
        t.send("\x18")
        t.expect("Copied")
        self.assertEqual((self.cwd/"clipboard.txt").read_text(),"4")
        t.send("\x16")
        t.expect("Image attached")
        t.send("look\r")
        t.expect("Ready")
        t.exit()
        self.assertIn("data:image/png",self.trace.read_text())
        self.assertNotIn("base64",next(self.state.rglob("*.jsonl")).read_text())

    def test_render_and_search(self):
        t=self.open("rich")
        t.send("show\r")
        t.expect("Ready")
        t.send("\x14")
        t.read(.2)
        t.send("\x1b[1;5H")
        visible=t.expect("Summary ready")
        self.assertIn("Result",visible)
        t.send("/search print\r")
        t.expect("Find:")
        t.send("\x1b")
        t.read(.2)
        t.send("/theme mono\r")
        t.expect("Theme · mono")
        t.send("/settings\r")
        t.expect("Terminal mode")
        t.send("\x1b")
        t.read(.2)
        t.exit()
    def test_keybindings_ime_and_theme(self):
        self.state.mkdir()
        (self.state/"keybindings.json").write_text(json.dumps({
            "app.session.new":"ctrl+n", "tui.input.newLine":["alt+j","ctrl+j"]}))
        t=self.open("echo",NO_COLOR="1")
        t.send("漢字 입력 é 🩸\x1bjŁódź")
        text=t.expect("Łódź")
        self.assertNotIn("\x1b[38;",text)
        t.send("\r")
        t.expect("Ready")
        t.send("\x0e")
        t.expect("New session")
        t.send("/hotkeys\r")
        t.expect("ctrl+n")
        t.exit()
        request=next(r for r in self.rows() if r.get("method")=="turn/start")
        self.assertEqual(request["params"]["input"][0]["text"],"漢字 입력 é 🩸\nŁódź")

    def test_mouse_and_overlay(self):
        self.stub("pbcopy","cat > selected")
        t=self.open("rich")
        t.send("long\r")
        t.expect("Ready")
        t.send("\x1b[<64;3;5M")
        t.expect("lines above")
        t.send("\x1b[1;5H")
        t.expect("Result")
        t.send("\x1b[<0;3;4M\x1b[<32;6;4M\x1b[<0;6;4m\x18")
        t.expect("Copied")
        self.assertIn("long",(self.cwd/"selected").read_text())
        t.send("\x1b[1;5F")
        t.read(.12)
        t.send("/theme\r")
        t.expect("Monochrome")
        t.send("\x1b[<0;5;27M")
        t.expect("Theme · light")
        t.exit()

    def test_real_image_and_capabilities(self):
        import zlib,binascii,sys
        def chunk(tag,body):
            return struct.pack(">I",len(body))+tag+body+struct.pack(">I",binascii.crc32(tag+body))
        png=b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",4,4,8,2,0,0,0))
        png+=chunk(b"IDAT",zlib.compress((b"\0"+b"\xff\x00\x33"*4)*4))+chunk(b"IEND",b"")
        path=self.cwd/"red pixel.png"
        path.write_bytes(png)
        t=self.open()
        t.send("\x1b[200~"+str(path)+"\x1b[201~")
        out=t.expect("Image attached")
        if sys.platform=="darwin":self.assertIn("▀",out)
        t.send("look\r")
        t.expect("Ready")
        t.send("/model second\r")
        t.expect("Model · second")
        t.send("/image red pixel.png\r")
        t.expect("Image attached")
        t.send("look again\r")
        t.expect("does not accept images")
        t.exit()
        self.assertEqual(sum(r.get("method")=="turn/start" for r in self.rows()),1)

    def test_deep_unicode_and_completion_cancel(self):
        folder=self.cwd/"one"/"two"/"three"
        folder.mkdir(parents=True)
        (folder/"Żółć file.txt").write_text("hi")
        t=self.open()
        t.send("review @Żó")
        t.expect("Żółć file.txt")
        t.send("\x1b")
        t.read(.16)
        t.send("!")
        t.expect("review @Żó!")
        t.send("\x03\x04")
        t.expect("\x1b[?1049l")

    def test_offline_and_resize_burst(self):
        t=self.open("disconnect")
        t.send("test\r")
        t.expect("disconnected")
        for i in range(15):
            t.resize(17+i*5,8+i)
            t.read(.02)
        t.resize(110,31)
        t.expect("Ask Pi")
        t.exit()
    def test_combined_workflow(self):
        self.fixture()
        t=self.open("daily","--allow-shell")
        t.send("fix @add.py")
        t.expect("Files ")
        t.send("\t\r")
        t.expect("Running tool")
        t.send("use an exact replacement\r")
        t.expect("queued")
        t.expect("verified")
        t.send("/thinking high\r")
        t.expect("Reasoning · high")
        t.send("/name combined\r")
        t.expect("Named combined")
        t.send("/clone\r")
        t.expect("Fork · combined")
        t.exit()
        t=self.open("daily","--allow-shell","-c")
        t.send("recall the fix\r")
        t.expect("remembered")
        t.exit()
        rows=self.rows()
        how=[r.get("method") for r in rows]
        self.assertEqual(how.count("turn/steer"),1)
        self.assertGreater(how.index("turn/steer"),next(i for i,r in enumerate(rows) if "result" in r))
        params=[r["params"] for r in rows if r.get("method")=="turn/start"]
        self.assertEqual(params[-1]["effort"],"high")
        self.assertIn("fix add.py",params[-1]["input"][0]["text"])
        self.assertIn("a + b",(self.cwd/"add.py").read_text())

    def test_private_input_while_busy(self):
        t=self.open("cancel","--allow-shell")
        t.send("wait\r")
        t.expect("Working")
        t.send("!!echo local-only\r")
        t.expect("Local commands")
        t.send("\x1b")
        t.expect("Interrupted")
        t.send("\x03\x04")
        t.expect("\x1b[?1049l")
        self.assertNotIn("local-only",self.trace.read_text())

    def test_overlays_and_trust(self):
        (self.cwd/"AGENTS.md").write_text("local directive")
        t=self.open()
        t.send("/trust\r")
        t.expect("Trust AGENTS")
        t.send("\x1b[B\r")
        t.expect("Project trusted")
        t.send("/reload\r")
        t.expect("Reloaded")
        t.send("hi\r")
        t.expect("Ready")
        t.send("/name named\r")
        t.expect("Named")
        t.send("/tree\r")
        t.expect("Tree ")
        t.send("L")
        t.expect("Label")
        t.send("first label\r")
        t.expect("first label")
        t.send("\x1b")
        t.read(.12)
        t.send("/resume\r")
        t.expect("Resume ")
        t.send("\x12renamed\r")
        t.expect("renamed")
        t.send("\x1b")
        t.read(.15)
        t.send("/new\r")
        t.expect("New session")
        t.send("/resume\r")
        t.expect("renamed")
        t.send("\x04")
        t.expect("archive")
        t.send("\x1b[B\r")
        t.expect("Session archived")
        t.exit()
        self.assertIn("local directive",self.trace.read_text())
        self.assertTrue(any(self.state.rglob("archive/*.jsonl")))

    def test_auth_ui_uses_fixture(self):
        t=self.open()
        t.send("/login\r")
        t.expect("login complete")
        t.send("/logout\r")
        t.expect("Confirm")
        t.send("\x1b[B\r")
        t.expect("logout complete")
        t.exit()
        self.assertFalse(list(self.state.rglob("*.jsonl")))
    def test_command_reference_and_optional_services(self):
        self.stub("pbcopy","cat > copied.txt")
        t=self.open()
        t.send("answer\r")
        t.expect("Ready")
        for cmd, result in [
            ("/session","messages on this branch"),
            ("/copy","Copied to clipboard"),
            ("/bug test description","Local diagnostic"),
            ("/changelog","Pi Blood 0.1.0"),
            ("/mcp","External MCP servers are disabled"),
            ("/llama","Only ChatGPT"),
            ("/theme light","Theme · light"),
            ("/mode regular","Terminal preferences updated"),
            ("/mode fullscreen","Terminal preferences updated")]:
            t.send(cmd+"\r")
            t.expect(result)
        t.send("/quit\r")
        t.expect("\x1b[?1049l")
        self.assertEqual(t.p.wait(3),0)
        self.assertEqual((self.cwd/"copied.txt").read_text(),"4")

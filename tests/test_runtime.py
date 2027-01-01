import json
import ssl
import subprocess
import threading
import shutil
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from test_cli import Sandbox


class Chunked(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def do_GET(self):
        self.send_response(200)
        self.send_header("Transfer-Encoding","chunked")
        self.end_headers()
        for b in (b"Hello ",b"\xf0\x9f",b"\xa9\xb8",b""):
            self.wfile.write(b"%x\r\n"%len(b)+b+b"\r\n")


class Transport(Sandbox):
    @unittest.skipUnless(shutil.which("openssl") and shutil.which("curl"),"needs OpenSSL and curl")
    def test_tls_chunked_response(self):
        key=self.base/"key.pem"
        cert=self.base/"cert.pem"
        subprocess.run(["openssl","req","-newkey","rsa:2048","-nodes","-x509","-days","1",
                        "-subj","/CN=localhost","-addext","subjectAltName=IP:127.0.0.1",
                        "-out",cert,"-keyout",key],check=True,capture_output=True)
        tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(cert,key)
        with HTTPServer(("127.0.0.1",0),Chunked) as http:
            http.socket=tls.wrap_socket(http.socket,server_side=True)
            threading.Thread(target=http.serve_forever,daemon=True).start()
            try:
                cmd=f"curl -qfsS --noproxy '*' --cacert ../cert.pem https://127.0.0.1:{http.server_port}/"
                result=self.call("--mode","json","--allow-shell","fetch",case="custom",
                                 calls=[["bash",{"command":cmd}]])
                event=next(e for e in map(json.loads,result.stdout.splitlines()) if e["type"]=="tool_execution_end")
                self.assertIn("Hello 🩸",event["result"]["content"][0]["text"])
            finally:
                http.shutdown()

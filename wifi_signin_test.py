"""Temporary home Wi-Fi parent test, HTTP, no real data or saved chats."""
import argparse
import ipaddress
import json
import secrets
import socket
import threading
from http.server import ThreadingHTTPServer
from http.client import HTTPConnection
from urllib.parse import urlencode

import elf
import lan_preview as preview
from private_signin_test import Gate

SIGNOUT = '<h1>Leave the workshop?</h1><form method="post" action="/logout"><button>Sign out</button></form>'

class WifiGate(Gate, preview.LanTest):
    timeout = 8

    def valid_host(self):
        return (super().valid_host() and
                ipaddress.ip_address(self.client_address[0]) in preview.NEIGHBORHOOD)

    def do_GET(self):
        with self.server.auth_lock:
            if not self.valid_host():
                return self.reply(403, "<p>Use the workshop address on your home Wi-Fi.</p>")
            if self.path == "/signout":
                return self.reply(200, SIGNOUT) if self.authorized() else self.reply(303, location="/login")
            if self.path != "/desk" or not self.authorized():
                return Gate.do_GET(self)
        self.path = "/"
        return preview.LanTest.do_GET(self)

    def do_POST(self):
        with self.server.auth_lock:
            if self.path != "/chat":
                return Gate.do_POST(self)
            if not self.valid_host() or not self.authorized():
                return self.send_json(403, {"error": "Sign in again to use this test."})
        return preview.LanTest.do_POST(self)

class ExclusiveServer(ThreadingHTTPServer):
    allow_reuse_address = False
    allow_reuse_port = False

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

def make_server(host, port, phrase):
    s = ExclusiveServer((host, port), WifiGate)
    preview.ADDRESS = s.host = f"{host}:{s.server_port}"
    s.phrase, s.token, s.expires, s.retry = phrase.encode(), "", 0, 0
    s.auth_lock = threading.Lock()
    return s

def self_test():
    preview.NEIGHBORHOOD = ipaddress.ip_network("127.0.0.1/32")
    preview.elf.ask_elf = lambda message: "Telescope test passed" if message == preview.DEMO else "Unexpected"
    test_code = str(secrets.randbelow(900000) + 100000)
    with make_server("127.0.0.1", 0, test_code) as s:
        thread = threading.Thread(target=s.serve_forever, daemon=True)
        thread.start()
        def req(method, path, data=None, cookie="", media="application/json"):
            conn = HTTPConnection(s.host, timeout=5)
            try:
                conn.request(method, path, data, {"Origin": "http://" + s.host, "Cookie": cookie, "Content-Type": media})
                resp = conn.getresponse()
                return resp.status, dict(resp.getheaders()), resp.read()
            finally:
                conn.close()
        try:
            assert req("GET", "/desk")[0] == 303
            assert req("POST", "/chat", "{}")[0] == 403
            code, headers, _ = req("POST", "/login", urlencode({"passphrase": test_code}), media="application/x-www-form-urlencoded")
            assert code == 303
            cookie = headers["Set-Cookie"].split(";", 1)[0]
            code, _, body = req("GET", "/desk", cookie=cookie)
            assert code == 200 and b"Short-wait build" in body and b"Send test wish" in body
            assert req("POST", "/chat", json.dumps({"message": "not the test wish"}), cookie)[0] == 400
            code, _, body = req("POST", "/chat", json.dumps({"message": preview.DEMO}), cookie)
            assert code == 200 and json.loads(body)["reply"] == "Telescope test passed"
            assert req("GET", "/signout", cookie=cookie)[0] == 200
            assert req("POST", "/logout", "", cookie)[0] == 303
            assert req("GET", "/desk", cookie=cookie)[0] == 303
        finally:
            s.shutdown()
            thread.join()
    print("PASS: signed-in workshop, preset-only chat, and sign-out; denied anonymous access.")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--self-test", action="store_true")
    if ap.parse_args().self_test:
        self_test()
    else:
        elf.ELF_RULES = (preview.HERE / "pip_personality.txt").read_text(encoding="utf-8").strip()
        preview.preview_page((preview.HERE / "workshop.html").read_text(encoding="utf-8"))
        one_time_code = str(secrets.randbelow(900000) + 100000)
        with make_server(preview.HOST, 8768, one_time_code) as site:
            print(f"Phone test ready at http://{site.host}/", flush=True)
            print(f"Temporary test code: {one_time_code} (do not share; changes at restart)", flush=True)
            site.serve_forever()

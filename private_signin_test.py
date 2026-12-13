"""Local-only sign-in experiment. No personal data, model calls, or persistent storage."""
import argparse
import getpass
import hmac
import json
import secrets
import time
from http.cookies import SimpleCookie, CookieError
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs

LOGIN = '<h1>North Pole test sign-in</h1><p>Parent preview. Use a new, throwaway passphrase.</p><form method="post" action="/login"><label>Passphrase <input name="passphrase" type="password" required maxlength="128" autocomplete="off"></label> <button>Sign in</button></form>'
DESK = '<h1>Pip&#39;s test desk</h1><p>Signed in. This test contains no real wishes or chat history.</p><form method="post" action="/logout"><button>Sign out</button></form>'

class Gate(BaseHTTPRequestHandler):
    timeout = 5

    def log_message(self, *_):
        pass

    def reply(self, code, html="", *, location=None, cookie=None):
        body = ("<!doctype html><html lang='en'><meta charset='utf-8'><title>North Pole test</title><main>" + html + "</main></html>").encode()
        self.send_response(code)
        for name, value in {
            "Content-Type": "text/html; charset=utf-8",
            "Content-Length": str(len(body)),
            "Cache-Control": "no-store",
            "Referrer-Policy": "same-origin",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'",
        }.items():
            self.send_header(name, value)
        if location:
            self.send_header("Location", location)
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(body)

    def authorized(self):
        if not self.server.token or self.server.expires <= time.monotonic():
            return False
        try:
            cookie = SimpleCookie(self.headers.get("Cookie", "")).get("pip_test")
            return bool(cookie and hmac.compare_digest(cookie.value.encode(), self.server.token.encode()))
        except CookieError:
            return False

    def request_origin(self):
        return "http://"+self.server.host

    def valid_host(self):
        return self.headers.get_all("Host") == [self.server.host]

    def do_GET(self):
        if not self.valid_host():
            return self.reply(403)
        if self.path == "/":
            return self.reply(303, location="/desk" if self.authorized() else "/login")
        if self.path == "/login":
            return self.reply(200, LOGIN)
        if self.path == "/desk":
            return self.reply(200, DESK) if self.authorized() else self.reply(303, location="/login")
        return self.reply(404)

    def do_POST(self):
        if not self.valid_host() or self.headers.get_all("Origin") != [self.request_origin()]:
            return self.reply(403, "<p>Sign-in request blocked. Open the local test address again.</p><a href='/login'>Back to sign-in</a>")
        if self.path == "/logout":
            if not self.authorized():
                return self.reply(403)
            self.server.token = ""
            return self.reply(303, location="/login", cookie="pip_test=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict")
        if self.path == "/chat":
            return self.reply(404 if self.authorized() else 403)
        if self.path != "/login" or self.headers.get_content_type() != "application/x-www-form-urlencoded":
            return self.reply(404)
        if time.monotonic() < self.server.retry:
            return self.reply(429, "<p>Wait a moment, then return to sign-in.</p>" + LOGIN)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 1 <= length <= 2048 or self.headers.get("Transfer-Encoding"):
                raise ValueError
            params = parse_qs(self.rfile.read(length).decode("utf-8"), max_num_fields=2)
            (phrase,) = params["passphrase"]
        except (ValueError, KeyError, OSError):
            return self.reply(400)
        if not hmac.compare_digest(phrase.encode(), self.server.phrase):
            self.server.retry = time.monotonic() + 2
            return self.reply(401, "<p>That passphrase did not match.</p>" + LOGIN)
        self.server.token = secrets.token_urlsafe(32)
        seconds = getattr(self.server, "session_seconds", 1200)
        self.server.expires = time.monotonic() + seconds
        return self.reply(303, location="/desk", cookie="pip_test=" + self.server.token + f"; Path=/; Max-Age={seconds}; HttpOnly; SameSite=Strict")

def server(phrase, port):
    s = HTTPServer(("127.0.0.1", port), Gate)
    s.host = f"127.0.0.1:{s.server_port}"
    s.phrase, s.token, s.expires, s.retry = phrase.encode(), "", 0, 0
    return s

def self_test():
    from http.client import HTTPConnection
    from threading import Thread
    from urllib.parse import urlencode
    phrase = str(secrets.randbelow(10000)).zfill(4)
    with server(phrase, 0) as s:
        t = Thread(target=s.serve_forever, daemon=True)
        t.start()
        def req(method, path, fields=None, cookie="", origin=None):
            headers = {"Content-Type": "application/x-www-form-urlencoded"}
            if cookie:
                headers["Cookie"] = cookie
            if method == "POST":
                headers["Origin"] = origin or "http://" + s.host
            conn = HTTPConnection(s.host, timeout=3)
            try:
                conn.request(method, path, urlencode(fields) if fields else None, headers)
                res = conn.getresponse()
                return res.status, dict(res.getheaders()), res.read()
            finally:
                conn.close()
        try:
            assert req("GET", "/desk")[0] == 303
            assert req("POST", "/chat")[0] == 403
            assert req("POST", "/login", {"passphrase": phrase}, origin="https://example.invalid")[0] == 403
            assert req("POST", "/login", {"passphrase": "wrong"})[0] == 401
            assert req("POST", "/login", {"passphrase": phrase})[0] == 429
            time.sleep(2.05)
            code, headers, _ = req("POST", "/login", {"passphrase": phrase})
            assert code == 303 and headers["Location"] == "/desk"
            cookie = headers["Set-Cookie"].split(";", 1)[0]
            assert req("GET", "/desk", cookie=cookie)[0] == 200
            assert req("GET", "/desk")[0] == 303
            assert req("POST", "/logout", cookie=cookie)[0] == 303
            assert req("GET", "/desk", cookie=cookie)[0] == 303
        finally:
            s.shutdown()
            t.join()
    print("PASS: blocked anonymous access and cross-site login; verified sign-in, rate limit, and logout.")

if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--self-test", action="store_true")
    if cli.parse_args().self_test:
        self_test()
    else:
        phrase = getpass.getpass("Enter a new throwaway test passphrase (4+ characters): ")
        if not 4 <= len(phrase) <= 128:
            raise SystemExit("Use 4 to 128 characters.")
        with server(phrase, 8767) as s:
            print(f"Local test sign-in: http://{s.host}/", flush=True)
            s.serve_forever()

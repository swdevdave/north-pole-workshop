"""One-time-code home Wi-Fi preview; no personal profile or saved history."""
import argparse
import ipaddress
import json
import threading
from http.client import HTTPConnection
from urllib.parse import urlencode

import elf
import lan_preview as lan
import pip_arrival
import pip_preview as pip
import workshop_desk_gate as gate
from wifi_signin_test import ExclusiveServer

class Tablet(gate.DeskGate, pip.Personal):
    def local(self):
        return self.valid_host()

    def do_GET(self):
        if not self.valid_host():
            return self.reply(403, "<p>Use the workshop address on your home Wi-Fi.</p>")
        if self.path == "/desk":
            return self.reply(303, location="/#desk")
        if self.path != "/":
            return super().do_GET()
        with self.server.auth_lock:
            signed_in = self.authorized()
        if signed_in:
            return pip.Page.show(self, self.server.tablet_page)
        return super().do_GET()

    def do_POST(self):
        if self.path not in ("/intro", "/chat"):
            return super().do_POST()
        with self.server.auth_lock:
            if not self.valid_host() or not self.authorized():
                return self.send_json(403, {"error": "Sign in again to use Pip's Desk."})
        if not self.server.chat_lock.acquire(blocking=False):
            return self.send_json(429, {"error": "Pip is still typing. Try again in a moment."})
        try:
            return pip.Personal.do_POST(self)
        finally:
            self.server.chat_lock.release()

def make_server(host,port):
    original=(pip.HERE/"workshop.html").read_text(encoding="utf-8")
    gate.render(original,False)
    page=pip.replace_welcome(original,pip.DEMO_HELLO)
    page=pip_arrival.enhance(page,True)
    notice='<p role="note" style="text-align:center">Wi-Fi preview: pretend wishes only. Please don’t share private details. Chats aren’t saved by this preview.</p>'
    page=gate.replace_one(page,'<main class="shell">','<main class="shell">'+notice+gate.SIGNOUT_FORM)
    elf.ELF_RULES=pip.RULES
    s=ExclusiveServer((host,port),Tablet)
    lan.ADDRESS=pip.local_chat.ADDRESS=s.host=f"{host}:{s.server_port}"
    s.token,s.expires,s.retry="",0,0
    s.auth_lock=threading.Lock()
    s.chat_lock=threading.Lock()
    s.used=set()
    s.print_codes=False
    s.tablet_page=page
    gate.issue(s)
    return s

def self_test():
    lan.NEIGHBORHOOD=ipaddress.ip_network("127.0.0.1/32")
    original=elf.ask_elf
    calls=[]
    def fake(message, **kwargs):
        calls.append((message, kwargs))
        return "Pip's test reply."
    elf.ask_elf=fake
    try:
        with make_server("127.0.0.1",0) as s:
            worker=threading.Thread(target=s.serve_forever,daemon=True)
            worker.start()
            def req(method,path,data=None,*,cookie="",form=False,origin=None):
                headers={"Origin":origin or "http://"+s.host,"Cookie":cookie,
                         "Content-Type":"application/x-www-form-urlencoded" if form else "application/json"}
                if form:
                    headers["X-Workshop-Dialog"]="1"
                c=HTTPConnection(s.host,timeout=5)
                try:
                    c.request(method,path,data,headers)
                    response=c.getresponse()
                    return response.status,dict(response.getheaders()),response.read()
                finally:
                    c.close()
            try:
                message=json.dumps({"message":"I want an Astro plushie"})
                assert b'id="desk-code"' in req("GET","/")[2]
                for route in ("/intro","/chat"):
                    assert req("POST",route,message)[0]==403
                code=s.phrase
                status,headers,_=req("POST","/login",urlencode({"passphrase":code.decode()}),form=True)
                assert status==204 and s.phrase!=code
                cookie=headers["Set-Cookie"].split(";",1)[0]
                page=req("GET","/",cookie=cookie)[2]
                assert b'id="pip-conversation"' in page and b"PipNudged" not in page
                assert b"SampleVisitor" not in page and "SampleVisitor" not in elf.ELF_RULES
                assert req("POST","/intro",message,cookie=cookie,origin="http://other.invalid")[0]==403
                assert req("POST","/intro",message,cookie=cookie)[0]==200 and calls
                assert "moon-themed" in calls[-1][1]["rules"]
                assert req("POST","/logout","",cookie=cookie)[0]==303
                assert req("POST","/chat",message,cookie=cookie)[0]==403
                assert req("POST","/login",urlencode({"passphrase":code.decode()}),form=True)[0]==401
            finally:
                s.shutdown()
                worker.join()
    finally:
        elf.ask_elf=original
    print("PASS: home Wi-Fi preview, one-use login, current chat flow, no personal profile.")

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--test",action="store_true")
    if ap.parse_args().test:
        self_test()
    else:
        with make_server(lan.HOST,8768) as site:
            print(f"Tablet preview ready at http://{site.host}/ (pretend wishes only)",flush=True)
            print("One-time workshop code: "+site.phrase.decode(),flush=True)
            site.print_codes=True
            site.serve_forever()

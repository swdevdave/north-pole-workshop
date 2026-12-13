"""Home Wi-Fi, pretend wishes only. Public workshop, one-use passcodes at Pip's Desk."""
import argparse
import ipaddress
import json
import secrets
import threading
from http.client import HTTPConnection
from urllib.parse import urlencode

import elf
import lan_preview as preview
from wifi_signin_test import WifiGate, ExclusiveServer

DIALOG = """<dialog id="desk-code" aria-labelledby="desk-code-title" style="width:min(28rem,88vw);border:2px solid #d5b46c;border-radius:20px;padding:1.5rem;background:#fff2d2;color:#173f38;box-shadow:0 18px 70px #102c29aa">
<h2 id="desk-code-title">Pip's Desk</h2><p>Enter a one-time workshop code from your grown-up.</p>
<form method="post" action="/login" style="display:grid;gap:12px">
<label for="desk-passphrase">Workshop code</label>
<input id="desk-passphrase" name="passphrase" type="password" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9]{6}" maxlength="6" aria-describedby="desk-code-error" required autofocus style="font-size:1.2rem;padding:.65rem">
<p id="desk-code-error" role="alert" style="color:#8b2020;margin:0"></p>
<button class="primary" type="submit">Open Pip's Desk</button>
<button type="button" id="desk-code-cancel">Keep exploring</button>
</form></dialog>
<style>#desk-code::backdrop{background:#102c29ab}</style>"""
PUBLIC_SCRIPT = """<script>
const deskCode=document.getElementById('desk-code');
const codeForm=deskCode.querySelector('form');
const codeField=document.getElementById('desk-passphrase');
const codeError=document.getElementById('desk-code-error');
const codeSubmit=codeForm.querySelector('button[type="submit"]');
codeField.addEventListener('input',()=>{codeError.textContent='';codeField.removeAttribute('aria-invalid');});
codeForm.addEventListener('submit',async e=>{
 e.preventDefault();
 if(codeSubmit.disabled)return;
 codeSubmit.disabled=true;
 codeError.textContent='';
 try{
  const result=await fetch('/login',{method:'POST',credentials:'same-origin',cache:'no-store',
    headers:{'X-Workshop-Dialog':'1'},body:new URLSearchParams({passphrase:codeField.value})});
  if(result.status===204){location.assign('/desk');return;}
  if(result.status===401||result.status===400){
    codeError.textContent='Code not valid. Ask your grown-up for the latest code and try again.';
    codeField.value='';codeField.setAttribute('aria-invalid','true');
  }else if(result.status===429){
    codeError.textContent='Wait a couple of seconds, then try again.';
  }else{codeError.textContent='Could not check the code. Reopen the workshop and try again.';}
 }catch{codeError.textContent='Could not reach the workshop. Check your Wi-Fi and try again.';}
 finally{codeSubmit.disabled=false;if(deskCode.open)codeField.focus();}
});
function openDeskCode(){if(!deskCode.open)deskCode.showModal();}
document.getElementById('desk-code-cancel').addEventListener('click',()=>deskCode.close());
deskCode.addEventListener('close',()=>{codeField.value='';codeError.textContent='';codeField.removeAttribute('aria-invalid');});
document.addEventListener('click',e=>{
 const a=e.target.closest('a[href="#desk"]');
 if(a){e.preventDefault();e.stopImmediatePropagation();openDeskCode();}
},true);
</script>"""
SIGNOUT_FORM = '<form method="post" action="/logout" style="margin:10px;text-align:right"><button type="submit">Sign out of Pip&#39;s Desk</button></form>'

def replace_one(page, before, after):
    if page.count(before) != 1:
        raise RuntimeError("Unexpected workshop markup; no page served.")
    return page.replace(before, after, 1)

def render(original, signed_in):
    page = preview.preview_page(original).decode("utf-8")
    page = replace_one(page, "Wi-Fi preview for grown-ups", "Home Wi-Fi workshop test")
    if signed_in:
        return replace_one(page, '<main class="shell">', '<main class="shell">'+SIGNOUT_FORM).encode("utf-8")
    page = replace_one(page, '<body>', '<body>'+DIALOG+PUBLIC_SCRIPT)
    page = replace_one(page, 'const route=readRoute();document.body.dataset.route=route;',
        "let route=readRoute();if(route==='desk'){openDeskCode();history.replaceState(null,'','/#home');route='home';}document.body.dataset.route=route;")
    page = replace_one(page, 'function startWait(){', 'function startWait(){openDeskCode();return;')
    return page.encode("utf-8")

def issue(s):
    code = str(secrets.randbelow(900000)+100000).encode()
    while code in s.used:
        code = str(secrets.randbelow(900000)+100000).encode()
    s.used.add(code)
    s.phrase = code
    if s.print_codes:
        print("New one-time workshop code: " + code.decode(), flush=True)

class DeskGate(WifiGate):
    def reply(self, code, html="", *, location=None, cookie=None):
        if self.command == "POST" and self.path == "/logout" and code == 303:
            location = "/"
        if self.command == "POST" and self.path == "/login" and code == 303 and location == "/desk":
            # WifiGate holds the auth lock here: consume before sending the session.
            issue(self.server)
        if self.command == "POST" and self.path == "/login" and self.headers.get("X-Workshop-Dialog") == "1":
            self.send_response(204 if code == 303 and location == "/desk" else code)
            self.send_header("Content-Length", "0")
            self.send_header("Cache-Control", "no-store")
            if cookie:
                self.send_header("Set-Cookie", cookie)
            self.end_headers()
            return
        return super().reply(code, html, location=location, cookie=cookie)

    def do_GET(self):
        if not self.valid_host():
            return self.reply(403, "<p>Open the workshop from your home Wi-Fi.</p>")
        if self.path == "/desk":
            return self.reply(303, location="/#desk")
        if self.path != "/":
            return super().do_GET()
        with self.server.auth_lock:
            signed_in = self.authorized()
        try:
            page = render((preview.HERE/"workshop.html").read_text(encoding="utf-8"), signed_in)
        except (OSError, RuntimeError):
            return self.reply(500, "<p>The workshop page could not load.</p>")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(page)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "same-origin")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(page)

def make_server(host, port, print_codes=False):
    s = ExclusiveServer((host,port),DeskGate)
    preview.ADDRESS=s.host=f"{host}:{s.server_port}"
    s.token,s.expires,s.retry="",0,0
    s.auth_lock=threading.Lock()
    s.used=set()
    s.print_codes=print_codes
    issue(s)
    return s

def self_test():
    preview.NEIGHBORHOOD=ipaddress.ip_network("127.0.0.1/32")
    preview.elf.ask_elf=lambda _: "Telescope test passed"
    with make_server("127.0.0.1",0) as s:
        t=threading.Thread(target=s.serve_forever,daemon=True)
        t.start()
        def req(method,path,data=None,cookie="",media="application/json",dialog=False):
            with_conn=HTTPConnection(s.host,timeout=4)
            try:
                headers={"Origin":"http://"+s.host,"Cookie":cookie,"Content-Type":media}
                if dialog:
                    headers["X-Workshop-Dialog"]="1"
                with_conn.request(method,path,data,headers)
                r=with_conn.getresponse()
                return r.status,dict(r.getheaders()),r.read()
            finally:
                with_conn.close()
        def login(code):
            return req("POST","/login",urlencode({"passphrase":code.decode()}),media="application/x-www-form-urlencoded")
        try:
            code=s.phrase
            status,_,body=req("GET","/")
            assert status==200 and b'<dialog id="desk-code"' in body and b'Toy Shelf' in body
            assert code not in body[:400] and b'openDeskCode();return;' in body
            assert req("POST","/chat","{}")[0]==403
            assert req("GET","/desk")[1]["Location"]=="/#desk"
            assert b"Code not valid" in body and b"desk-code-error" in body
            result,headers,_=req("POST","/login",urlencode({"passphrase":code.decode()}),media="application/x-www-form-urlencoded",dialog=True)
            assert result==204 and s.phrase!=code
            cookie=headers["Set-Cookie"].split(";",1)[0]
            body=req("GET","/",cookie=cookie)[2]
            assert b'<dialog id="desk-code"' not in body and b'Sign out of Pip' in body
            assert req("POST","/chat",json.dumps({"message":preview.DEMO}),cookie)[0]==200
            assert req("POST","/logout","",cookie)[1]["Location"]=="/"
            assert req("POST","/chat","{}",cookie)[0]==403
            bad=req("POST","/login",urlencode({"passphrase":code.decode()}),media="application/x-www-form-urlencoded",dialog=True)
            assert bad[0]==401 and bad[2]==b"" and "Set-Cookie" not in bad[1]
        finally:
            s.shutdown()
            t.join()
    print("PASS: public workshop, desk sign-in, one-use code rotation, gated test wish, and logout.")

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--self-test", action="store_true")
    if ap.parse_args().self_test:
        self_test()
    else:
        elf.ELF_RULES=(preview.HERE/"pip_personality.txt").read_text(encoding="utf-8").strip()
        render((preview.HERE/"workshop.html").read_text(encoding="utf-8"),False)
        with make_server(preview.HOST,8768) as s:
            print(f"Workshop ready at http://{s.host}/",flush=True)
            print("One-time workshop code: "+s.phrase.decode(),flush=True)
            s.print_codes=True
            s.serve_forever()

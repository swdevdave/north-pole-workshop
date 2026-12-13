"""North Pole revision one: home Wi-Fi, one-time code, reviewed local notes."""
import argparse
import ipaddress
import hashlib
import hmac
import time
from http.cookies import SimpleCookie, CookieError
import json
import os
import re
from pathlib import Path
import tempfile
from threading import Thread,Lock
from http.client import HTTPConnection
from urllib.parse import urlencode

import elf
import lan_preview as lan
import pip_preview as pip
import pip_tablet_preview as tablet
import pip_memory_preview as mem
import workshop_desk_gate as gate
from wifi_signin_test import ExclusiveServer

NOTES=Path(os.environ.get("LOCALAPPDATA", Path.home()))/"NorthPoleWorkshopDemo"/"RevisionOne"/"general.json"
REMEMBER_SECONDS=30*24*60*60

class RevisionOne(tablet.Tablet):
    store_highlight=mem.MemoryPreview.store_highlight
    handle_memory=mem.MemoryPreview.handle_memory
    memory_rules=mem.MemoryPreview.memory_rules

    def valid_host(self):
        fields=self.headers.get_all("Host") or []
        return (len(fields)==1 and fields[0].lower() in self.server.allowed_hosts and
                ipaddress.ip_address(self.client_address[0]) in lan.NEIGHBORHOOD)

    def request_origin(self):
        fields=self.headers.get_all("Host") or []
        return "http://"+fields[0].lower() if self.valid_host() else ""

    def authorized(self):
        record=self.server.remembered_device
        if not record or record["expires"]<=time.time():
            return False
        try:
            cookie=SimpleCookie(self.headers.get("Cookie","")).get("pip_test")
            if not cookie:
                return False
            digest=hashlib.sha256(cookie.value.encode("ascii")).hexdigest()
            return hmac.compare_digest(digest,record["digest"])
        except (CookieError,UnicodeError):
            return False

    def reply(self,code,html="",*,location=None,cookie=None):
        if self.command=="POST" and code==303 and self.path in ("/login","/logout"):
            if self.path=="/login":
                record={"digest":hashlib.sha256(self.server.token.encode("ascii")).hexdigest(),
                        "expires":int(time.time())+REMEMBER_SECONDS}
            else:
                record={}
            try:
                mem.write_notes(self.server.device_path,record)
            except OSError:
                return super().reply(503,"<p>Could not update the remembered tablet. Try again.</p>")
            self.server.remembered_device=record
        return super().reply(code,html,location=location,cookie=cookie)

    def do_POST(self):
        if self.path=="/wish-highlights":
            with self.server.auth_lock:
                if not self.valid_host() or not self.authorized():
                    return self.send_json(403,{"error":"Sign in before saving highlights."})
                return mem.MemoryPreview.do_POST(self)
        return super().do_POST()

WISH_WIRE_JS="\nconst wishWireSeen=new Set(),wishWireQueue=[];\nlet wishWireTimer=null;\nfunction acceptedWireWishes(message){\n if(/[@\\d<>]|https?:|www\\.|\\b(address|street|avenue|road|lane|school|phone|password|email|zip|secret|hurt|kill|die|died|my name|i live|my mom|my dad)\\b/i.test(message))return [];\n const results=[];\n for(const part of message.split(/[.!?\\n;]+/)){\n  const match=part.trim().match(/^(?:remember (?:this |my )?wish\\s*:\\s*|(?:for Christmas[,\\s]+)?I (?:really )?(?:want|wish for|would love|would like|hope to get)\\s+|I['’]d (?:really )?(?:like|love)\\s+|my (?:top |Christmas )?wish is\\s+)(.+)$/i);\n  if(!match)continue;\n  const value=match[1].replace(/\\s+for Christmas$/i,'').replace(/\\s+/g,' ').trim();\n  if(value.length<3||value.length>80||!/^[\\p{L}][\\p{L}\\p{M}\\s’'&,()-]*$/u.test(value)||/^(?:to |you |my |nothing\\b)|\\b(?:because|please tell|but)\\b/i.test(value))continue;\n  results.push(value);\n }\n return results;\n}\nfunction showNextWireWish(){\n const spot=$('private-wire-entry');\n if(!wishWireQueue.length){spot.textContent='';wishWireTimer=null;return;}\n spot.textContent=wishWireName+': '+wishWireQueue.shift();\n wishWireTimer=setTimeout(showNextWireWish,8500);\n}\nfunction addWireWishes(message){\n for(const value of acceptedWireWishes(message)){\n  const key=value.toLowerCase().replace(/^(?:a |an |some |the )/,'');\n  if(wishWireSeen.has(key))continue;\n  wishWireSeen.add(key);\n  wishWireQueue.push(value);\n }\n if(wishWireTimer===null&&wishWireQueue.length)showNextWireWish();\n}"

def normalize_wish_name(name):
    if name is None:
        return "Your wish"
    name=name.strip()
    if not 1<=len(name)<=24 or not name[0].isalpha() or not name[-1].isalpha() or not all(
            c.isalpha() or c in "-'’" for c in name):
        raise ValueError("Use one short first name or nickname, without a surname or initials.")
    return name


def add_private_wish_wire(page,wish_name):
    page=gate.replace_one(page, '<button type="button" id="pause-ticker"', '<span id="private-wire-entry" role="status" aria-atomic="true" style="max-width:100%;overflow-wrap:anywhere;font-weight:bold"></span><button type="button" id="pause-ticker"')
    page=gate.replace_one(page, "</head>", "<style>#private-wire-entry:empty{display:none}@media(max-width:650px){.ticker:has(#private-wire-entry:not(:empty)){flex-wrap:wrap}#private-wire-entry{order:3;flex-basis:100%;text-align:center}}</style></head>")
    page=gate.replace_one(page, "turn(0);drawDraft();drawRooms();", "const wishWireName="+json.dumps(wish_name)+";\n"+WISH_WIRE_JS+"\nturn(0);drawDraft();drawRooms();")
    return gate.replace_one(page, "   const parts=pipBubbles(payload.reply);", "   if(current===generation&&!controller.signal.aborted)addWireWishes(message);\n   const parts=pipBubbles(payload.reply);")

def make_server(host,port,path,context="",local_name=None,*,wish_name=None):
    wish_name=normalize_wish_name(wish_name)
    if local_name and ("." not in local_name or not all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?",label) for label in local_name.lower().split("."))):
        raise ValueError("Choose a local DNS name such as north.pole.")
    original=(pip.HERE/"workshop.html").read_text(encoding="utf-8")
    gate.render(original,False)
    page=pip.pip_arrival.enhance(pip.replace_welcome(original,pip.DEMO_HELLO),True)
    notice='<p role="note" style="text-align:center">North Pole Workshop | Home Wi-Fi. Only highlights you choose to save stay on this computer. Please don’t share private details.</p>'
    page=gate.replace_one(page,'<main class="shell">','<main class="shell">'+notice+gate.SIGNOUT_FORM.replace("Sign out of Pip&#39;s Desk","Forget this tablet"))
    page=gate.replace_one(page,'<p class="hint" id="hint">',mem.REVIEW_HTML+'<p class="hint" id="hint">')
    page=gate.replace_one(page,"turn(0);drawDraft();drawRooms();",mem.REVIEW_JS+"\nturn(0);drawDraft();drawRooms();")
    elf.ELF_RULES=pip.RULES+("\n\n"+context if context else "")
    s=ExclusiveServer((host,port),RevisionOne)
    lan.ADDRESS=pip.local_chat.ADDRESS=s.host=f"{host}:{s.server_port}"
    s.allowed_hosts={s.host.lower()}
    if s.server_port==80:
        s.allowed_hosts.add(host.lower())
    if local_name:
        alias=local_name.lower()
        s.allowed_hosts.add(f"{alias}:{s.server_port}")
        if s.server_port==80:
            s.allowed_hosts.add(alias)
    s.token,s.expires,s.retry="",0,0
    s.auth_lock=Lock()
    s.chat_lock=Lock()
    s.used=set()
    s.print_codes=False
    s.session_seconds=REMEMBER_SECONDS
    s.note_path=path
    s.device_path=path.parent/"remembered_tablet.json"
    try:
        stored=json.loads(s.device_path.read_text(encoding="utf-8"))
        s.remembered_device=stored if (isinstance(stored,dict) and
            isinstance(stored.get("digest"),str) and len(stored["digest"])==64 and
            isinstance(stored.get("expires"),int)) else {}
    except (OSError,ValueError):
        s.remembered_device={}
    s.tablet_page=add_private_wish_wire(page,wish_name)
    gate.issue(s)
    return s

def self_test():
    assert normalize_wish_name(None)=="Your wish"
    assert normalize_wish_name(" Luna ")=="Luna"
    for invalid in ("", "First Last", "</script>", "Alex9"):
        try:
            normalize_wish_name(invalid)
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid wish name was accepted.")
    lan.NEIGHBORHOOD=ipaddress.ip_network("127.0.0.1/32")
    original=elf.ask_elf
    seen=[]
    def fake(message,**kwargs):
        seen.append(kwargs["rules"])
        return "Test reply"
    elf.ask_elf=fake
    try:
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"general.json"
            def session(fn):
                with make_server("127.0.0.1",0,path,"Fictional profile marker: Juniperbutton",wish_name="Testnickname") as s:
                    t=Thread(target=s.serve_forever,daemon=True);t.start()
                    def req(method,url,payload=None,*,cookie="",form=False,origin=None):
                        headers={"Origin":origin or "http://"+s.host,"Cookie":cookie,
                                 "Content-Type":"application/x-www-form-urlencoded" if form else "application/json"}
                        if form:
                            headers["X-Workshop-Dialog"]="1"
                        c=HTTPConnection(s.host,timeout=5)
                        try:
                            c.request(method,url,payload,headers)
                            r=c.getresponse()
                            return r.status,dict(r.getheaders()),r.read()
                        finally:
                            c.close()
                    def login():
                        code=s.phrase
                        field=urlencode({"passphrase":code.decode()})
                        status,headers,_=req("POST","/login",field,form=True)
                        assert status==204 and f"Max-Age={REMEMBER_SECONDS}" in headers["Set-Cookie"] and s.phrase!=code
                        return headers["Set-Cookie"].split(";",1)[0],field
                    try:
                        fn(req,login)
                    finally:
                        s.shutdown();t.join()
            chat=lambda text:json.dumps({"message":text})
            wishes=lambda *values:json.dumps({"items":list(values)})
            def initial(req,login):
                _,_,page=req("GET","/")
                assert b'id="desk-code"' in page and b'id="review-wishes"' not in page and b"Juniperbutton" not in page
                assert b"private-wire-entry" not in page and b"addWireWishes" not in page and b"Milo R." in page and b"Testnickname" not in page
                assert req("POST","/chat",chat("Hi"))[0]==403
                assert req("POST","/wish-highlights",wishes("a toy train"))[0]==403
                cookie,used=login()
                assert req("POST","/login",used,form=True)[0]==401
                _,_,page=req("GET","/",cookie=cookie)
                assert b'id="review-wishes"' in page and b'id="pip-conversation"' in page and b"Juniperbutton" not in page
                assert b"private-wire-entry" in page and b"addWireWishes(message)" in page and b'const wishWireName="Testnickname"' in page
                assert req("POST","/intro",chat("I want a toy train"),cookie=cookie)[0]==200
                assert "Juniperbutton" in seen[-1]
                assert not path.exists()
                assert req("POST","/wish-highlights",wishes("22 Fake Street"),cookie=cookie)[0]==400
                assert req("POST","/wish-highlights",wishes("a telescope"),cookie=cookie,origin="http://other.invalid")[0]==403
                assert req("POST","/wish-highlights",wishes("a telescope"),cookie=cookie)[0]==200
                assert req("POST","/chat",chat("Remember this wish: a dragon puzzle"),cookie=cookie)[0]==200
                assert mem.read_notes(path)==["a dragon puzzle","a telescope"]
                assert req("POST","/logout","",cookie=cookie)[0]==303
                assert req("POST","/wish-highlights",wishes("a new gift"),cookie=cookie)[0]==403
            returned_cookie=[]
            def reopened(req,login):
                cookie,_=login()
                returned_cookie.append(cookie)
                device=path.parent/"remembered_tablet.json"
                assert cookie.split("=",1)[1] not in device.read_text(encoding="utf-8")
                assert req("POST","/chat",chat("What Christmas wishes did I save?"),cookie=cookie)[0]==200
                assert "a telescope" in seen[-1] and "a dragon puzzle" in seen[-1]
            session(initial)
            session(reopened)
            def remembers(req,login):
                cookie=returned_cookie[0]
                _,_,page=req("GET","/",cookie=cookie)
                assert b'id="review-wishes"' in page
                assert b'function startWait()' in page
                assert req("POST","/chat",chat("What Christmas wishes did I save?"),cookie=cookie)[0]==200
                assert req("POST","/logout","",cookie=cookie)[0]==303
            session(remembers)
            def revoked(req,login):
                cookie=returned_cookie[0]
                assert req("POST","/chat",chat("What Christmas wishes did I save?"),cookie=cookie)[0]==403
            session(revoked)
            mem.write_notes(path,[])
            def cleared(req,login):
                cookie,_=login()
                assert req("POST","/chat",chat("What Christmas wishes did I save?"),cookie=cookie)[0]==200
                assert "a telescope" not in seen[-1] and "a dragon puzzle" not in seen[-1]
            session(cleared)
    finally:
        elf.ask_elf=original
    print("PASS: one-time code, 30-day remembered device, new login, restart reuse, revocation, protected saves and JSON recall across restarts.")

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    choices=parser.add_mutually_exclusive_group()
    choices.add_argument("--test",action="store_true")
    choices.add_argument("--show",action="store_true")
    choices.add_argument("--clear",action="store_true")
    parser.add_argument("--local-name",help="Exact local DNS alias configured on your home network.")
    parser.add_argument("--port",type=int,choices=(80,8768),default=8768)
    parser.add_argument("--wish-name",help="Optional first name or nickname shown only on the signed-in Wish Wire.")
    args=parser.parse_args()
    try:
        normalize_wish_name(args.wish_name)
    except ValueError as error:
        parser.error(str(error))
    if args.test:
        self_test()
    elif args.show:
        print(json.dumps(mem.read_notes(NOTES),indent=2,ensure_ascii=False))
    elif args.clear:
        mem.write_notes(NOTES,[])
        print("Revision one saved highlights cleared.")
    else:
        context=json.loads(pip.PROFILE.read_text(encoding="utf-8-sig"))["context"] if pip.PROFILE.exists() else ""
        with make_server(lan.HOST,args.port,NOTES,context,args.local_name,wish_name=args.wish_name) as site:
            address=args.local_name or lan.HOST
            suffix="" if args.port==80 else f":{args.port}"
            print(f"North Pole revision one ready at http://{address}{suffix}/",flush=True)
            print("One-time workshop code: "+site.phrase.decode(),flush=True)
            site.print_codes=True
            site.serve_forever()

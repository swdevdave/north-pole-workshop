"""Temporary adult Wi-Fi test. It neither saves conversations nor accepts real wishes."""
import ipaddress
import os
import json
import threading
import time
from http.server import ThreadingHTTPServer
from pathlib import Path

import elf
from server import ChatServer

HOST = os.environ.get("NORTH_POLE_HOST", "127.0.0.1")
PORT = 8766
ADDRESS = f"{HOST}:{PORT}"
NEIGHBORHOOD = ipaddress.ip_network(os.environ.get("NORTH_POLE_NETWORK", "127.0.0.1/32"))
_ALLOWED = tuple(map(ipaddress.ip_network, ("127.0.0.0/8", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")))
if not any(NEIGHBORHOOD.subnet_of(net) for net in _ALLOWED) or ipaddress.ip_address(HOST) not in NEIGHBORHOOD:
    raise ValueError("Choose a local host inside one private IPv4 network.")
HERE = Path(__file__).resolve().parent
DEMO = "I want a telescope for Christmas!"
LOCK = threading.Lock()
NEXT = 0.0
PAGE = b""


class LanTest(ChatServer):
    timeout = 12

    def is_local(self):
        return (self.headers.get("Host") == ADDRESS and
                ipaddress.ip_address(self.client_address[0]) in NEIGHBORHOOD)

    def do_GET(self):
        if not self.is_local():
            return self.send_json(403, {"error": "Use the Wi-Fi preview address."})
        if self.path != "/":
            return self.send_json(404, {"error": "Open the workshop front page."})
        try:
            page = preview_page((HERE / "workshop.html").read_text(encoding="utf-8"))
        except (OSError, RuntimeError):
            return self.send_json(500, {"error": "Could not open the current workshop.html."})
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(page)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
            "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
            "connect-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(page)

    def do_POST(self):
        global NEXT
        if not self.is_local() or self.headers.get("Origin") != f"http://{ADDRESS}":
            return self.send_json(403, {"error": "Send from the Wi-Fi workshop preview."})
        if self.path != "/chat" or self.headers.get_content_type() != "application/json":
            return self.send_json(404, {"error": "Use the workshop test button."})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 1 <= length <= 4096:
                raise ValueError
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict) or data.get("message") != DEMO:
                raise ValueError
        except (ValueError, OSError):
            return self.send_json(400, {"error": "This preview only accepts the preset telescope example."})
        if not LOCK.acquire(blocking=False):
            return self.send_json(429, {"error": "Pip is already testing. Try again in a moment."})
        try:
            if time.monotonic() < NEXT:
                return self.send_json(429, {"error": "Wait a few seconds and try again."})
            # The model receives this fixed string, never browser-supplied text.
            NEXT = time.monotonic() + 3
            reply = elf.ask_elf(DEMO)
        except (OSError, ValueError, RuntimeError, KeyError, IndexError, TypeError):
            NEXT = time.monotonic() + 3
            return self.send_json(502, {"error": "Check that LM Studio is running on the 5080."})
        finally:
            LOCK.release()
        return self.send_json(200, {"reply": reply})


def preview_page(original):
    build = 'Short-wait build (9-12 seconds)' if 'duration=9+Math.floor(Math.random()*4)' in original else 'Earlier wait build'
    notice = ('<div role="note" style="padding:8px 14px;background:#173f38;color:#fff2d2;text-align:center">'
              f'Wi-Fi preview for grown-ups | {build} | Telescope test only</div>')
    def replace_once(old, new):
        nonlocal original
        if original.count(old) != 1:
            raise RuntimeError("The workshop page differs from the tested version. No LAN preview started.")
        original = original.replace(old, new, 1)
    replace_once('<main class="shell">','<main class="shell">'+notice)
    replace_once('id="wish" required maxlength="500"','id="wish" readonly value="'+DEMO+'" maxlength="500"')
    replace_once('>Send</button></div>','>Send test wish</button></div>')
    replace_once('Just wishes, please. Don’t share an address, school, or other private details.',
                 'This Wi-Fi preview sends only the telescope example.')
    replace_once("message=wish.value.trim();", "message="+json.dumps(DEMO)+";")
    # Keep the demo word-for-word even after using a Toy Shelf button.
    original=original.replace("wish.readOnly=false","wish.readOnly=true")
    original=original.replace("$('wish').readOnly=false","$('wish').readOnly=true")
    original=original.replace("$('wish').value=''", "$('wish').value="+json.dumps(DEMO))
    original=original.replace("wish.value=''", "wish.value="+json.dumps(DEMO))
    original=original.replace("$('wish').value=draft", "$('wish').value="+json.dumps(DEMO))
    return original.encode("utf-8")


if __name__ == "__main__":
    PAGE = preview_page((HERE / "workshop.html").read_text(encoding="utf-8"))
    elf.ELF_RULES = (HERE / "pip_personality.txt").read_text(encoding="utf-8").strip()
    with ThreadingHTTPServer((HOST, PORT), LanTest) as server:
        print(f"North Pole Wi-Fi preview ready at http://{ADDRESS}/ [reads the current page on refresh]", flush=True)
        server.serve_forever()

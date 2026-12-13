import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from elf import ask_elf

HOST = "127.0.0.1"
PORT = 8765
ADDRESS = f"{HOST}:{PORT}"


class ChatServer(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send_json(self, status, data):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.headers.get("Host") != ADDRESS:
            return self.send_json(403, {"error": "Use the local address."})
        if self.headers.get("Origin") not in (None, f"http://{ADDRESS}"):
            return self.send_json(403, {"error": "Only the local chat page can call this."})
        if self.path != "/chat":
            return self.send_json(404, {"error": "Use /chat."})
        if self.headers.get_content_type() != "application/json":
            return self.send_json(415, {"error": "Send JSON."})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 1 <= length <= 4096:
                raise ValueError
            data = json.loads(self.rfile.read(length))
            wish = data.get("message") if isinstance(data, dict) else None
            if not isinstance(wish, str) or not 1 <= len(wish.strip()) <= 500:
                raise ValueError
        except ValueError:
            return self.send_json(400, {"error": "Send a message of 1-500 characters."})
        try:
            reply = ask_elf(wish.strip())
        except (OSError, ValueError, RuntimeError, KeyError, IndexError, TypeError):
            return self.send_json(502, {"error": "Check that LM Studio is running and the model is loaded."})
        self.send_json(200, {"reply": reply})


if __name__ == "__main__":
    with HTTPServer((HOST, PORT), ChatServer) as server:
        print(f"Local elf server listening at http://{ADDRESS}", flush=True)
        server.serve_forever()
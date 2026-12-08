"""The HTTP surface: GET /health, GET /notes, GET /notes?q=<word>, POST /notes."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import socketserver
from urllib.parse import parse_qs, urlparse

from . import VERSION, search, store


def handler(folder):
    class Handler(BaseHTTPRequestHandler):
        def reply(self, status, body):
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            url = urlparse(self.path)
            if url.path == "/health":
                self.reply(200, {"ok": True, "version": VERSION})
            elif url.path == "/notes":
                notes = store.load(folder)
                word = parse_qs(url.query).get("q", [""])[0]
                self.reply(200, search.find(notes, word) if word else notes)
            else:
                self.reply(404, {"error": "not found"})

        def do_POST(self):
            if urlparse(self.path).path != "/notes":
                self.reply(404, {"error": "not found"})
                return
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))) or b"{}")
                text = body["text"]
            except (ValueError, KeyError, TypeError):
                self.reply(400, {"error": "send JSON with a text field"})
                return
            if not isinstance(text, str) or not text.strip():
                self.reply(400, {"error": "text must not be empty"})
                return
            self.reply(201, store.add(folder, text))

        def log_message(self, *args):
            pass

    return Handler


class Server(ThreadingHTTPServer):
    def server_bind(self):
        """Bind, and take the address for the server's name. The standard server asks the resolver for a name for
        its address at this point; on some machines that answer takes longer than a launch should wait, and
        nothing here uses the name."""
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


def serve(port, folder):
    server = Server(("127.0.0.1", port), handler(folder))
    print(f"listening on {server.server_address[1]}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()

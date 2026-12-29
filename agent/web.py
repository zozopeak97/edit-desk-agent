"""The web page and the HTTP API. Listens on this computer only."""
import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PAGE = Path(__file__).with_name("static") / "index.html"


def make_server(agent, port):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, status, body, kind="application/json"):
            data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", f"{kind}; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(data)

        def local(self):
            """Stops another website from talking to the agent through the browser."""
            host = self.headers.get("Host", "")
            origin = self.headers.get("Origin")
            return (re.fullmatch(r"(127\.0\.0\.1|localhost)(:\d+)?", host) is not None
                    and (origin is None or origin == f"http://{host}"))

        def do_GET(self):
            if not self.local():
                return self.reply(403, {"error": "local requests only"})
            if self.path == "/":
                return self.reply(200, PAGE.read_bytes(), "text/html")
            self.reply(404, {"error": "not found"})

        def do_POST(self):
            if not self.local():
                return self.reply(403, {"error": "local requests only"})
            if self.path != "/api/chat" or self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                return self.reply(404, {"error": "POST JSON to /api/chat"})
            try:
                length = int(self.headers.get("Content-Length", ""))
                if not 0 < length <= 8000:
                    raise ValueError
                body = json.loads(self.rfile.read(length))
                message, session = body["message"].strip(), str(body.get("session", "web"))[:64]
                if not message or len(message) > 2000:
                    raise ValueError
            except (ValueError, KeyError, TypeError, AttributeError):
                return self.reply(400, {"error": "send {\"message\": text up to 2000 characters}"})
            self.reply(200, agent.ask(message, session))

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def serve(agent, port):
    server = make_server(agent, port)
    print(f"Open http://127.0.0.1:{server.server_port}/ (stop with Ctrl+C)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass

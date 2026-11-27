"""Run the web interface on the Python engine: python serve.py [--synthetic] [--port 8000]"""
import argparse
import json
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from icu.config import ROOT
from icu.data import load_patients
from icu.session import Session
from icu.synthetic import synthetic_pool


class Handler(SimpleHTTPRequestHandler):
    session, lock = None, threading.Lock()

    def log_message(self, *args):
        pass

    def reply(self, action, body=None):
        with self.lock:
            data = json.dumps(self.session.handle(action, body)).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/api/state":
            return self.reply("state")
        if self.path in ("/", "/index.html"):
            self.path = "/index.html"
            return super().do_GET()
        self.send_error(404)

    def do_POST(self):
        if self.path not in ("/api/reset", "/api/set", "/api/step"):
            return self.send_error(404)
        length = int(self.headers.get("Content-Length") or 0)
        self.reply(self.path.rsplit("/", 1)[1], json.loads(self.rfile.read(length) or b"{}"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--synthetic", action="store_true")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    Handler.session = Session(synthetic_pool() if args.synthetic else load_patients(), args.synthetic)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), partial(Handler, directory=str(ROOT)))
    print(f"Open http://127.0.0.1:{args.port}  (Ctrl-C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass

#!/usr/bin/env python3
"""Live dashboard for screen-recording. Binds to 127.0.0.1 only, so open it through an
SSH tunnel:  ssh -p 22222 -L 8080:localhost:8080 you@SERVER   then visit http://localhost:8080"""
import argparse
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from honeylib import Honeypot

HERE = os.path.dirname(os.path.abspath(__file__))
lock = threading.Lock()
state = {"hp": None, "last": 0.0, "json": b"{}"}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, code, body, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            with open(os.path.join(HERE, "dashboard.html"), "rb") as f:
                return self.reply(200, f.read(), "text/html; charset=utf-8")
        if self.path.startswith("/api/stats"):
            with lock:
                if time.time() - state["last"] > 1:
                    try:
                        state["hp"].refresh()
                        state["json"] = json.dumps(state["hp"].snapshot()).encode()
                    except Exception as e:  # keep serving the last good snapshot
                        print("refresh error:", e, flush=True)
                    state["last"] = time.time()
                body = state["json"]
            return self.reply(200, body, "application/json")
        self.reply(404, b"not found", "text/plain")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="/opt/honeypot")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8080)
    a = ap.parse_args()
    state["hp"] = Honeypot(a.base)
    print(f"dashboard on http://{a.host}:{a.port}  (data: {a.base})", flush=True)
    ThreadingHTTPServer((a.host, a.port), Handler).serve_forever()

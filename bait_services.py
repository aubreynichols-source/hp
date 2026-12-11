#!/usr/bin/env python3
"""Fake bait services for the honeypot experiment. Nothing here is real or exploitable.

  * Port 8899: a fake Solana validator JSON-RPC endpoint. It answers the calls that
    validator scanners make (getHealth, getVersion, getIdentity, getSlot, ...).
  * Port 80:   a fake web server that just logs what bots probe for.

Every request is written as one JSON line to LOG_DIR/bait.json, and the dashboard
reads that file. Request bodies are capped and nothing is ever executed.
"""
import argparse
import json
import os
import random
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MAX_BODY = 16 * 1024
_lock = threading.Lock()
LOG_PATH = None
START = time.time()
# Fake identity: a random base58-looking string. It is not a real key.
B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
FAKE_IDENTITY = "".join(random.choice(B58) for _ in range(44))


def log(event):
    event["timestamp"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    line = json.dumps(event, ensure_ascii=False)
    with _lock, open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def clip(s, n=300):
    s = s if isinstance(s, str) else json.dumps(s, ensure_ascii=False)
    return s if len(s) <= n else s[:n] + "…"


class Base(BaseHTTPRequestHandler):
    timeout = 10
    server_version = "nginx/1.18.0"
    sys_version = ""

    def log_message(self, *a):
        pass

    def read_body(self):
        try:
            n = min(int(self.headers.get("Content-Length") or 0), MAX_BODY)
        except ValueError:
            n = 0
        return self.rfile.read(n) if n > 0 else b""

    def send(self, code, body, ctype="text/html"):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)


class WebBait(Base):
    def handle_any(self):
        body = self.read_body()
        log({
            "eventid": "bait.web", "src_ip": self.client_address[0],
            "method": self.command, "path": clip(self.path, 300),
            "ua": clip(self.headers.get("User-Agent", ""), 200),
            "body": clip(body.decode("utf-8", "replace"), 300) if body else "",
        })
        if self.path in ("/", "/index.html"):
            self.send(200, "<html><head><title>prod-db-01</title></head><body><h1>It works</h1></body></html>")
        else:
            self.send(404, "<html><head><title>404 Not Found</title></head><body><center><h1>404 Not Found</h1></center><hr><center>nginx/1.18.0</center></body></html>")

    do_GET = do_POST = do_PUT = do_HEAD = do_DELETE = do_OPTIONS = do_PATCH = handle_any


class SolanaRPCBait(Base):
    server_version = ""

    def rpc_result(self, method):
        slot = 310_000_000 + int((time.time() - START) / 0.4)
        return {
            "getHealth": "ok",
            "getVersion": {"solana-core": "2.1.14", "feature-set": 3271415109},
            "getIdentity": {"identity": FAKE_IDENTITY},
            "getSlot": slot,
            "getBlockHeight": slot - 18_000_000,
            "getEpochInfo": {"absoluteSlot": slot, "blockHeight": slot - 18_000_000, "epoch": 717,
                             "slotIndex": slot % 432000, "slotsInEpoch": 432000, "transactionCount": None},
            "getBalance": {"context": {"slot": slot}, "value": 0},
            "getGenesisHash": "5eykt4UsFv8P8NJdTREpY1vzqKqZKvdpKuc147dw2N9d",
        }.get(method)

    def handle_one(self, req, ip, ua):
        method = req.get("method") if isinstance(req, dict) else None
        rid = req.get("id") if isinstance(req, dict) else None
        log({
            "eventid": "bait.solana_rpc", "src_ip": ip, "method": clip(str(method), 80),
            "params": clip(req.get("params", "") if isinstance(req, dict) else req, 300), "ua": ua,
        })
        result = self.rpc_result(method)
        if result is None:
            return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "Method not found"}}
        return {"jsonrpc": "2.0", "id": rid, "result": result}

    def do_POST(self):
        ip, ua = self.client_address[0], clip(self.headers.get("User-Agent", ""), 200)
        raw = self.read_body()
        try:
            req = json.loads(raw or b"{}")
        except ValueError:
            log({"eventid": "bait.solana_rpc", "src_ip": ip, "method": "(invalid json)",
                 "params": clip(raw.decode("utf-8", "replace")), "ua": ua})
            return self.send(400, json.dumps({"jsonrpc": "2.0", "error": {"code": -32700, "message": "Parse error"}, "id": None}), "application/json")
        out = [self.handle_one(r, ip, ua) for r in req[:50]] if isinstance(req, list) else self.handle_one(req, ip, ua)
        self.send(200, json.dumps(out), "application/json")

    def do_GET(self):
        log({"eventid": "bait.solana_rpc", "src_ip": self.client_address[0], "method": "GET " + clip(self.path, 120),
             "params": "", "ua": clip(self.headers.get("User-Agent", ""), 200)})
        self.send(405, "Used HTTP Method is not allowed. POST or OPTIONS is required", "text/plain")


def serve(port, handler):
    srv = ThreadingHTTPServer(("0.0.0.0", port), handler)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    print(f"bait listening on :{port} ({handler.__name__})", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--log-dir", default=os.environ.get("LOGS_DIRECTORY", "/var/log/honeypot-bait"))
    ap.add_argument("--web-port", type=int, default=80)
    ap.add_argument("--rpc-port", type=int, default=8899)
    a = ap.parse_args()
    os.makedirs(a.log_dir, exist_ok=True)
    LOG_PATH = os.path.join(a.log_dir, "bait.json")
    serve(a.web_port, WebBait)
    serve(a.rpc_port, SolanaRPCBait)
    while True:
        time.sleep(3600)

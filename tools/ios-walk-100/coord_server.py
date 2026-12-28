#!/usr/bin/env python3
"""Local HTTP coordinator for the real-chat iOS build 100.1 walk."""

from __future__ import annotations

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import subprocess
import threading
import time
from urllib.parse import parse_qs, urlparse


SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")


class WalkCoordState:
    def __init__(self, out_dir: Path, shot_dir: Path, udid: str) -> None:
        self.out_dir = out_dir
        self.shot_dir = shot_dir
        self.udid = udid
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.shot_dir.mkdir(parents=True, exist_ok=True)

        self.lock = threading.Lock()
        self.next_cmd_id = 0
        self.latest_cmd: dict[str, object] | None = None
        self.acks: dict[str, object] = {}
        self.host_ready = False

        self.log_fp = (self.out_dir / "walk.log").open("a", encoding="utf-8")
        self.records_fp = (self.out_dir / "records.jsonl").open("a", encoding="utf-8")

    def close(self) -> None:
        with self.lock:
            for fp in (self.log_fp, self.records_fp):
                try:
                    fp.flush()
                    fp.close()
                except Exception:
                    pass

    def log(self, msg: str) -> None:
        ts = time.strftime("%H:%M:%S")
        line = f"[{ts}] {msg}"
        with self.lock:
            self.log_fp.write(line + "\n")
            self.log_fp.flush()
        print(line, flush=True)

    def add_record(self, rec: dict[str, object]) -> None:
        with self.lock:
            rec = dict(rec)
            rec["ts"] = round(time.time(), 3)
            self.records_fp.write(json.dumps(rec, ensure_ascii=False) + "\n")
            self.records_fp.flush()

    def enqueue(self, action: str, params: dict[str, object]) -> dict[str, object]:
        with self.lock:
            self.next_cmd_id += 1
            cmd = {"cmdId": self.next_cmd_id, "action": action, "params": params}
            self.latest_cmd = cmd
            return cmd

    def poll_cmd(self, after: int) -> dict[str, object] | None:
        with self.lock:
            self.host_ready = True
            if self.latest_cmd and int(self.latest_cmd["cmdId"]) > after:
                return self.latest_cmd
            return None

    def ack(self, cmd_id: int, result: object) -> None:
        with self.lock:
            self.acks[str(cmd_id)] = result

    def get_ack(self, cmd_id: int) -> tuple[bool, object]:
        with self.lock:
            key = str(cmd_id)
            if key in self.acks:
                return True, self.acks[key]
            return False, None


def make_handler(state: WalkCoordState):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args) -> None:  # noqa: A002
            return

        def _json(self, code: int, obj: object) -> None:
            data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _body(self) -> bytes:
            n = int(self.headers.get("Content-Length") or "0")
            return self.rfile.read(n) if n > 0 else b""

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            qs = parse_qs(parsed.query)
            if parsed.path == "/health":
                self._json(200, {"ok": True, "hostReady": state.host_ready})
                return
            if parsed.path == "/cmd":
                after = int((qs.get("after") or ["0"])[0])
                self._json(200, {"cmd": state.poll_cmd(after)})
                return
            if parsed.path == "/ack":
                cmd_id = int((qs.get("cmdId") or ["0"])[0])
                found, res = state.get_ack(cmd_id)
                self._json(200, {"found": found, "result": res})
                return
            self._json(404, {"error": "not found"})

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            qs = parse_qs(parsed.query)
            raw = self._body()
            if parsed.path == "/cmd":
                payload = json.loads(raw.decode("utf-8"))
                cmd = state.enqueue(str(payload.get("action") or ""), payload.get("params") or {})
                self._json(200, {"ok": True, "cmd": cmd})
                return
            if parsed.path == "/ack":
                payload = json.loads(raw.decode("utf-8"))
                state.ack(int(payload.get("cmdId") or 0), payload.get("result"))
                self._json(200, {"ok": True})
                return
            if parsed.path == "/log":
                state.log(raw.decode("utf-8", errors="replace").strip())
                self._json(200, {"ok": True})
                return
            if parsed.path == "/record":
                state.add_record(json.loads(raw.decode("utf-8")))
                self._json(200, {"ok": True})
                return
            if parsed.path == "/reset-host":
                with state.lock:
                    state.host_ready = False
                self._json(200, {"ok": True})
                return
            if parsed.path == "/screenshot":
                raw_name = (qs.get("name") or ["shot"])[0]
                safe = SAFE_NAME.sub("_", raw_name).strip("._") or "shot"
                out_path = state.shot_dir / f"{safe}.png"
                proc = subprocess.run(
                    ["xcrun", "simctl", "io", state.udid, "screenshot", str(out_path)],
                    capture_output=True,
                    text=True,
                    timeout=20,
                    check=False,
                )
                self._json(200 if proc.returncode == 0 else 500, {"ok": proc.returncode == 0, "path": str(out_path)})
                return
            self._json(404, {"error": "not found"})

    return Handler


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=18782)
    parser.add_argument("--udid", required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--shot-dir", type=Path, required=True)
    args = parser.parse_args()

    state = WalkCoordState(args.out_dir, args.shot_dir, args.udid)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(state))
    print(f"[coord] listening on http://127.0.0.1:{args.port} udid={args.udid}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        state.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

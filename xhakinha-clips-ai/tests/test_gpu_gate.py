"""Botão Ligar/Desligar: o painel só abre/fecha o portão no coordenador (simulado aqui)."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import requests

from tests.test_web_security import server, admin  # noqa: F401

STATE = {"launch_enabled": False, "tasks": [{"status": "queued", "needs": '["gpu"]'}, {"status": "queued", "needs": "[]"}],
         "executors": []}
SEEN = []


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, d, code=200):
        b = json.dumps(d).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        SEEN.append(("GET", self.path, self.headers.get("Authorization"), self.headers.get("X-Requested-With"), self.headers.get("User-Agent")))
        self._send(STATE)

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        d = json.loads(self.rfile.read(n) or b"{}")
        SEEN.append(("POST", self.path, d))
        STATE["launch_enabled"] = d["enabled"]
        self._send({"ok": True})


def test_gpu_gate(server, admin, monkeypatch):
    # sem variáveis: não configurado
    monkeypatch.delenv("XH_COORD_URL", raising=False); monkeypatch.delenv("XH_ADMIN_TOKEN", raising=False)
    assert admin.get(server + "/api/gpu").json() == {"configured": False}
    assert admin.post(server + "/api/gpu", json={"enabled": True}).status_code == 400
    # sem login: bloqueado
    assert requests.get(server + "/api/gpu").status_code in (401, 403)
    srv = HTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("XH_COORD_URL", f"http://127.0.0.1:{srv.server_port}"); monkeypatch.setenv("XH_ADMIN_TOKEN", "tok-teste")
    g = admin.get(server + "/api/gpu").json()
    assert g == {"configured": True, "launch_enabled": False, "queued_gpu": 1, "kaggle_active": False}
    assert SEEN[0][2] == "Bearer tok-teste" and SEEN[0][3] == "XHK" and SEEN[0][4].startswith("xhakinha")
    assert admin.post(server + "/api/gpu", json={"enabled": "sim"}).status_code == 400
    r = admin.post(server + "/api/gpu", json={"enabled": True}).json()
    assert r["launch_enabled"] is True and ("POST", "/api/admin/kaggle-launch", {"enabled": True}) in SEEN
    assert admin.post(server + "/api/gpu", json={"enabled": False}).json()["launch_enabled"] is False
    srv.shutdown()

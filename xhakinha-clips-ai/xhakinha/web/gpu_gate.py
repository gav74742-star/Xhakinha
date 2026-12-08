"""Portão de GPU: liga/desliga a autorização de início do worker (Kaggle) no coordenador (Cloudflare D1).

O painel só abre/fecha o portão. Quem inicia o Kaggle é o workflow `kaggle-trigger` do GitHub (a cada 30 min),
que só dispara se este portão estiver ligado e houver trabalho de GPU na fila.
Variáveis (Render): XH_COORD_URL e XH_ADMIN_TOKEN.
"""
from __future__ import annotations

import json
import os

import requests

UA = "xhakinha-panel/1"


def _cfg() -> tuple[str, str]:
    return os.environ.get("XH_COORD_URL", "").strip().rstrip("/"), os.environ.get("XH_ADMIN_TOKEN", "").strip()


def configured() -> bool:
    u, t = _cfg()
    return bool(u and t)


def _headers(token: str) -> dict:
    return {"Authorization": "Bearer " + token, "X-Requested-With": "XHK", "User-Agent": UA}


def get_state() -> dict:
    u, t = _cfg()
    if not (u and t):
        return {"configured": False}
    r = requests.get(u + "/api/state", headers=_headers(t), timeout=15)
    r.raise_for_status()
    s = r.json()
    tasks = s.get("tasks") or []

    def needs_gpu(x):
        n = x.get("needs")
        if isinstance(n, str):
            try:
                n = json.loads(n)
            except ValueError:
                n = []
        return "gpu" in (n or [])

    return {
        "configured": True,
        "launch_enabled": s.get("launch_enabled") is True,
        "queued_gpu": sum(1 for x in tasks if x.get("status") == "queued" and needs_gpu(x)),
        "kaggle_active": any(e.get("status") == "active" and str(e.get("provider", "")).startswith("kaggle")
                             for e in (s.get("executors") or [])),
    }


def set_enabled(enabled: bool) -> dict:
    u, t = _cfg()
    if not (u and t):
        raise ValueError("XH_COORD_URL e XH_ADMIN_TOKEN não configurados no Render")
    r = requests.post(u + "/api/admin/kaggle-launch", json={"enabled": bool(enabled)}, headers=_headers(t), timeout=15)
    if r.status_code >= 400:
        raise ValueError(f"coordenador respondeu {r.status_code}")
    return get_state()

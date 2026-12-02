"""/api/status: com latencia simulada de 0,2 s por consulta (Turso), deve responder rapido e usar cache."""
import time

import requests

from xhakinha.db import Store
from tests.test_web_security import server, admin  # noqa: F401


def test_status_rapido_e_cache(server, admin, monkeypatch):
    oq, oo = Store.q, Store.one
    monkeypatch.setattr(Store, "q", lambda self, *a, **k: (time.sleep(0.2), oq(self, *a, **k))[1])
    monkeypatch.setattr(Store, "one", lambda self, *a, **k: (time.sleep(0.2), oo(self, *a, **k))[1])
    t = time.time(); r = admin.get(server + "/api/status"); d1 = time.time() - t
    assert r.status_code == 200 and "platforms" in r.json()
    t = time.time(); r = admin.get(server + "/api/status"); d2 = time.time() - t
    print(f"\nprimeira={d1:.2f}s cache={d2:.2f}s")
    assert d1 < 4.0  # antes: ~43 consultas x 0,2 s = ~8,6 s
    assert d2 < 0.5

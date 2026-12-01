"""Site público em / (início, termos, privacidade) e painel em /app."""
import socket
import threading
import time

import pytest
import requests
import uvicorn

from xhakinha.web.app import create_app


@pytest.fixture()
def base(engine, settings):
    app = create_app(settings, engine=engine, run_engine=False)
    sock = socket.socket(); sock.bind(("127.0.0.1", 0)); port = sock.getsockname()[1]; sock.close()
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    t = threading.Thread(target=srv.run, daemon=True); t.start()
    url = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            requests.get(url + "/api/health", timeout=1); break
        except Exception:
            time.sleep(0.05)
    yield url
    srv.should_exit = True; t.join(5)


def test_raiz_e_site_publico_sem_login(base):
    r = requests.get(base + "/")
    assert r.status_code == 200
    assert "Xhakinha Clips AI" in r.text and 'id="app"' not in r.text       # não é o painel
    assert 'href="terms.html"' in r.text and 'href="privacy.html"' in r.text
    assert 'rel="icon"' in r.text


@pytest.mark.parametrize("path,trecho", [("/terms.html", "Terms of Service"), ("/privacy.html", "Privacy Policy"),
                                         ("/style.css", "--grad"), ("/robots.txt", "User-agent")])
def test_paginas_publicas(base, path, trecho):
    r = requests.get(base + path)
    assert r.status_code == 200 and trecho in r.text


def test_icones_publicos(base):
    for p in ("/icon.png", "/favicon.png"):
        r = requests.get(base + p)
        assert r.status_code == 200 and r.content[:8] == b"\x89PNG\r\n\x1a\n"


def test_painel_fica_em_app_e_api_continua_protegida(base):
    r = requests.get(base + "/app")
    assert r.status_code == 200 and 'id="app"' in r.text
    assert requests.get(base + "/api/status").status_code == 401
    assert requests.get(base + "/api/health").status_code == 200


def test_arquivo_de_verificacao_na_raiz_e_servido(base):
    from xhakinha.web.app import PUBLIC
    f = PUBLIC / "tiktokTESTE123.txt"
    f.write_text("tiktok-developers-site-verification=abc", encoding="utf-8")
    try:
        r = requests.get(base + "/tiktokTESTE123.txt")
        assert r.status_code == 200 and "site-verification" in r.text
    finally:
        f.unlink()


def test_pagina_inexistente_nao_expoe_painel(base):
    assert requests.get(base + "/nao-existe-xyz").status_code == 404

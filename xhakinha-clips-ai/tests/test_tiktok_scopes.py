"""O login do TikTok só pede os escopos habilitados no app (senão o TikTok recusa tudo com erro de 'scope')."""
from urllib.parse import parse_qs, urlparse

from xhakinha.publish.tiktok import DEFAULT_SCOPES, authorize_url

BASE = "https://www.tiktok.com/v2/auth/authorize/"


def _scope(monkeypatch, env=None):
    if env is None:
        monkeypatch.delenv("TIKTOK_SCOPES", raising=False)
    else:
        monkeypatch.setenv("TIKTOK_SCOPES", env)
    q = parse_qs(urlparse(authorize_url("KEY", "https://x.test/api/oauth/tiktok/callback", "st", BASE)).query)
    return q["scope"][0].split(",")


def test_escopos_padrao_sao_so_os_do_login_kit_e_content_posting(monkeypatch):
    sc = _scope(monkeypatch)
    assert sc == ["user.info.basic", "video.publish", "video.upload"]
    assert "video.list" not in sc and DEFAULT_SCOPES == ",".join(sc)


def test_escopos_podem_ser_trocados_por_variavel_de_ambiente(monkeypatch):
    assert _scope(monkeypatch, "user.info.basic, video.upload") == ["user.info.basic", "video.upload"]


def test_demais_parametros_continuam_corretos(monkeypatch):
    monkeypatch.delenv("TIKTOK_SCOPES", raising=False)
    q = parse_qs(urlparse(authorize_url("KEY", "https://x.test/cb", "st", BASE)).query)
    assert q["client_key"] == ["KEY"] and q["response_type"] == ["code"]
    assert q["redirect_uri"] == ["https://x.test/cb"] and q["state"] == ["st"]

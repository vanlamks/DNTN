import importlib, os, time
import pytest

pytest.importorskip("jwt")


def _auth():
    os.environ.setdefault("JWT_SECRET", "x" * 40)
    import src.persistence.auth as a
    return importlib.reload(a)


def test_reset_token_roundtrip_and_single_use():
    a = _auth()
    old = "$2b$12$hashcu"
    tok = a.create_reset_token(7, old)
    d = a.decode_reset_token(tok)
    assert d and d["user_id"] == 7
    assert a.reset_token_matches(d["pf"], old)
    new = "$2b$12$hashmoi"
    assert not a.reset_token_matches(d["pf"], new)  # đã đổi mật khẩu → token cũ vô hiệu


def test_reset_token_rejects_garbage_and_wrong_type():
    a = _auth()
    assert a.decode_reset_token("abc.def.ghi") is None
    import jwt
    wrong = jwt.encode({"type": "access", "sub": "1", "pf": "x"}, a.JWT_SECRET, algorithm=a.JWT_ALGORITHM)
    assert a.decode_reset_token(wrong) is None


def test_mail_not_configured_in_dev(monkeypatch):
    from src.persistence import mailer
    monkeypatch.delenv("SMTP_USER", raising=False)
    monkeypatch.delenv("SMTP_PASSWORD", raising=False)
    assert mailer.mail_configured() is False
    assert mailer.send_mail("a@b.vn", "s", "body") is False

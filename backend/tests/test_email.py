"""Tests for the email extension (SMTP is mocked via the factory seam)."""

import asyncio

import pytest

import app.extensions.email as email_module
from app.extensions.email import EmailService


class FakeSMTP:
    sent: list = []
    logins: list = []
    init_args: tuple = ()

    def __init__(self, host, port):
        FakeSMTP.init_args = (host, port)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return None

    def login(self, username, password):
        FakeSMTP.logins.append((username, password))

    def send_message(self, message):
        FakeSMTP.sent.append(message)


@pytest.fixture(autouse=True)
def reset_state():
    FakeSMTP.sent = []
    FakeSMTP.logins = []
    FakeSMTP.init_args = ()
    yield


def _patch_settings(monkeypatch, **overrides) -> None:
    defaults = {
        "SMTP_HOST": "smtp.example.com",
        "SMTP_PORT": 465,
        "SMTP_USERNAME": "user",
        "SMTP_PASSWORD": "pass",
        "SMTP_FROM": "from@example.com",
        "SMTP_TLS": True,
    }
    defaults.update(overrides)
    for key, value in defaults.items():
        monkeypatch.setattr(email_module.settings, key, value)


def test_send_plain_text_uses_ssl(monkeypatch) -> None:
    _patch_settings(monkeypatch)
    service = EmailService(smtp_factory=FakeSMTP)

    asyncio.run(
        service.send(
            to=["a@example.com", "b@example.com"],
            subject="hi",
            content="body",
        )
    )

    assert FakeSMTP.init_args == ("smtp.example.com", 465)
    assert len(FakeSMTP.sent) == 1
    message = FakeSMTP.sent[0]
    assert message["From"] == "from@example.com"
    assert message["To"] == "a@example.com, b@example.com"
    assert message["Subject"] == "hi"
    body = message.get_body(preferencelist=("plain",))
    assert body.get_content() == "body\n"
    assert FakeSMTP.logins == [("user", "pass")]


def test_send_html_adds_alternative(monkeypatch) -> None:
    _patch_settings(monkeypatch, SMTP_PORT=587, SMTP_TLS=False, SMTP_USERNAME="")
    service = EmailService(smtp_factory=FakeSMTP)

    asyncio.run(
        service.send(
            to="c@example.com",
            subject="hi",
            content="<b>body</b>",
            html=True,
        )
    )

    message = FakeSMTP.sent[0]
    plain = message.get_body(preferencelist=("plain",))
    html = message.get_body(preferencelist=("html",))
    assert plain is not None
    assert html.get_content().strip() == "<b>body</b>"
    assert FakeSMTP.logins == []


def test_send_failure_logs_and_reraises(monkeypatch) -> None:
    class BrokenSMTP(FakeSMTP):
        def send_message(self, message):
            raise ConnectionRefusedError("boom")

    _patch_settings(monkeypatch)
    service = EmailService(smtp_factory=BrokenSMTP)

    with pytest.raises(ConnectionRefusedError):
        asyncio.run(service.send(to="a@example.com", subject="hi", content="body"))

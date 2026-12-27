"""SMTP email support built on the standard library, sent via threadpool."""

from collections.abc import Callable
from email.message import EmailMessage
from smtplib import SMTP, SMTP_SSL

from loguru import logger
from starlette.concurrency import run_in_threadpool

from app.config.settings import settings


class EmailService:
    """Send plain/HTML emails through the SMTP server configured in settings."""

    def __init__(
        self,
        smtp_factory: Callable[..., SMTP] | None = None,
    ) -> None:
        """Create the service.

        Args:
            smtp_factory: optional factory returning an SMTP-like client
                (context manager with ``login``/``send_message``); defaults to
                ``SMTP_SSL`` or ``SMTP`` based on ``settings.SMTP_TLS``.
                Intended as a test seam.
        """
        self._smtp_factory = smtp_factory

    @staticmethod
    def _build_message(
        to: str | list[str], subject: str, content: str, html: bool
    ) -> EmailMessage:
        message = EmailMessage()
        message["From"] = settings.SMTP_FROM
        message["To"] = ", ".join(to if isinstance(to, list) else [to])
        message["Subject"] = subject
        if html:
            message.set_content("Please view this email in an HTML client.")
            message.add_alternative(content, subtype="html")
        else:
            message.set_content(content)
        return message

    async def send(
        self,
        *,
        to: str | list[str],
        subject: str,
        content: str,
        html: bool = False,
    ) -> None:
        """Send an email asynchronously.

        Args:
            to: one recipient address or a list of addresses
            subject: email subject
            content: plain-text body, or HTML body when ``html`` is True
            html: send ``content`` as an HTML body

        Raises:
            smtplib.SMTPException: connection, auth or delivery failures
        """
        message = self._build_message(to, subject, content, html)
        try:
            await run_in_threadpool(self._smtp_send, message)
        except Exception:
            logger.error(f"send email to {message['To']} failed")
            raise

    def _smtp_send(self, message: EmailMessage) -> None:
        if self._smtp_factory is not None:
            client_cls = self._smtp_factory
        elif settings.SMTP_TLS:
            client_cls = SMTP_SSL
        else:
            client_cls = SMTP
        with client_cls(settings.SMTP_HOST, settings.SMTP_PORT) as client:
            if settings.SMTP_USERNAME:
                client.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            client.send_message(message)


email_service = EmailService()

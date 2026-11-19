"""Deliver audit events to subscribed webhooks (P4-12).

Events are queued by the audit collector and only published from the session's
``after_commit`` hook, so a rolled-back write never notifies anyone and the
request never waits for an HTTP call. Delivery failures are recorded in
``webhook_delivery`` and retried a bounded number of times.
"""

import asyncio
import hashlib
import hmac
import ipaddress
import json
import socket
import time
from datetime import datetime
from urllib.parse import urlparse

import aiohttp
from sqlalchemy.future import select

from app.config.settings import settings
from app.database.core import SessionLocal
from app.extensions import logger

from .models import Webhook, WebhookDelivery

#: Keep task references so a fire-and-forget delivery is not collected mid-flight.
_running: set[asyncio.Task] = set()


def schedule_events(events: list[dict]) -> None:
    """Publish events in the background, if there is a loop to run them on.

    Commits made by the CLI or a migration have no event loop; those events are
    dropped rather than blocking the caller.
    """
    if not events:
        return
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return
    task = loop.create_task(_publish_all(events))
    _running.add(task)
    task.add_done_callback(_running.discard)


async def _publish_all(events: list[dict]) -> None:
    for event in events:
        try:
            await _publish(event)
        except Exception as exc:  # noqa: BLE001 - a delivery must never break anything else
            logger.error(f"Webhook publish failed for {event.get('event')}: {exc}")


async def _publish(event: dict) -> None:
    async with SessionLocal() as session:
        hooks = (
            await session.scalars(
                select(Webhook).where(Webhook.valid_state == True)  # noqa: E712
            )
        ).all()

    now = datetime.now()
    matched = [
        hook
        for hook in hooks
        if (hook.expiry_at is None or hook.expiry_at > now)
        and ("*" in (hook.events or []) or event["event"] in (hook.events or []))
    ]
    if not matched:
        return
    await asyncio.gather(
        *(_deliver(hook, event) for hook in matched), return_exceptions=True
    )


async def _deliver(hook: Webhook, event: dict) -> None:
    body = json.dumps(event, ensure_ascii=False, default=str).encode("utf-8")
    for attempt in range(1, settings.WEBHOOK_MAX_ATTEMPTS + 1):
        status_code: int | None = None
        error: str | None = None
        try:
            await _ensure_safe_url(hook.url)
            status_code, error = await _post(hook, body)
        except Exception as exc:  # noqa: BLE001 - every failure is a delivery record
            error = str(exc) or type(exc).__name__
        await _record(hook.id, event["event"], attempt, status_code, error)
        if status_code is not None and 200 <= status_code < 300:
            return
        if attempt < settings.WEBHOOK_MAX_ATTEMPTS:
            await asyncio.sleep(
                settings.WEBHOOK_RETRY_BASE_SECONDS * (2 ** (attempt - 1))
            )


async def _post(hook: Webhook, body: bytes) -> tuple[int, str | None]:
    timestamp = str(int(time.time()))
    signature = hmac.new(
        hook.secret.encode("utf-8"),
        f"{timestamp}.".encode("utf-8") + body,
        hashlib.sha256,
    ).hexdigest()
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "black-panther-webhook/1.0",
        "X-BP-Timestamp": timestamp,
        "X-BP-Signature": f"v1={signature}",
    }
    timeout = aiohttp.ClientTimeout(total=settings.WEBHOOK_TIMEOUT_SECONDS)
    async with aiohttp.ClientSession(timeout=timeout) as client:
        async with client.post(
            hook.url, data=body, headers=headers, allow_redirects=False
        ) as response:
            # Read a bounded amount so a huge response cannot exhaust memory.
            payload = await response.content.read(settings.WEBHOOK_MAX_RESPONSE_BYTES)
            error = None
            if not 200 <= response.status < 300:
                error = (
                    f"HTTP {response.status}: {payload[:500].decode(errors='replace')}"
                )
            return response.status, error


async def _record(
    webhook_id: int,
    event: str,
    attempt: int,
    status_code: int | None,
    error: str | None,
) -> None:
    async with SessionLocal() as session:
        session.add(
            WebhookDelivery(
                webhook_id=webhook_id,
                event=event,
                attempt=attempt,
                status_code=status_code,
                error=error,
            )
        )
        await session.commit()


def _is_blocked(address: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """Reject addresses a server must never be tricked into calling."""
    return (
        address.is_loopback
        or address.is_private
        or address.is_link_local
        or address.is_multicast
        or address.is_reserved
        or address.is_unspecified
    )


async def _ensure_safe_url(url: str) -> None:
    """Reject non-HTTP schemes and hosts resolving to internal addresses.

    ``shortcut: the name is resolved once and aiohttp resolves it again, so a
    rebinding DNS server could still swap in an internal address; pin the
    resolved address if that threat matters.``

    Raises:
        ValueError: When the URL or any resolved address is not allowed.
    """
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("Only http and https URLs are allowed")
    if not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Invalid webhook URL")
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    loop = asyncio.get_running_loop()
    infos = await loop.getaddrinfo(parsed.hostname, port, type=socket.SOCK_STREAM)
    if not infos:
        raise ValueError("Webhook host did not resolve")
    for info in infos:
        address = ipaddress.ip_address(info[4][0])
        # ``::ffff:127.0.0.1`` is loopback in IPv4 but not by IPv6 flags.
        address = getattr(address, "ipv4_mapped", None) or address
        if _is_blocked(address):
            raise ValueError(f"Webhook host resolves to a blocked address: {address}")

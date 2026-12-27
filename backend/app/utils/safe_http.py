"""Outbound HTTP with SSRF protection (P5-6).

Only http/https; every resolved address must be public; redirects are not
followed; responses are bounded.
"""

from __future__ import annotations

import asyncio
import ipaddress
import socket
from urllib.parse import urlparse

import aiohttp

DEFAULT_TIMEOUT = 5.0
DEFAULT_MAX_BYTES = 65536


def _is_blocked(address) -> bool:
    return (
        address.is_loopback
        or address.is_private
        or address.is_link_local
        or address.is_multicast
        or address.is_reserved
        or address.is_unspecified
    )


async def ensure_safe_url(url: str) -> None:
    """Reject non-HTTP schemes, credentials and internal addresses.

    Raises:
        ValueError: When the URL or any resolved address is not allowed.
    """
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("Only http and https URLs are allowed")
    if not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Invalid URL")
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    infos = await asyncio.get_running_loop().getaddrinfo(
        parsed.hostname, port, type=socket.SOCK_STREAM
    )
    if not infos:
        raise ValueError("Host did not resolve")
    for info in infos:
        address = ipaddress.ip_address(info[4][0])
        address = getattr(address, "ipv4_mapped", None) or address
        if _is_blocked(address):
            raise ValueError(f"Host resolves to a blocked address: {address}")


async def post(
    url: str,
    body: bytes,
    *,
    headers: dict[str, str] | None = None,
    timeout: float = DEFAULT_TIMEOUT,
    max_bytes: int = DEFAULT_MAX_BYTES,
) -> tuple[int, str]:
    """POST ``body`` after an SSRF check; returns (status, truncated text)."""
    await ensure_safe_url(url)
    client_timeout = aiohttp.ClientTimeout(total=timeout)
    async with aiohttp.ClientSession(timeout=client_timeout) as client:
        async with client.post(
            url, data=body, headers=headers, allow_redirects=False
        ) as response:
            text = await response.content.read(max_bytes)
            return response.status, text.decode(errors="replace")


__all__ = ["ensure_safe_url", "post"]

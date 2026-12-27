"""Read-only server and cache monitoring (RuoYi-style server/cache pages)."""

import os
import platform
import resource
import shutil
import sys
import time

from app.extensions import redis_client

_PROCESS_START = time.time()


def server_info() -> dict:
    """Host and process figures available without extra dependencies."""
    load_average = None
    if hasattr(os, "getloadavg"):
        try:
            load_average = [round(value, 2) for value in os.getloadavg()]
        except OSError:
            load_average = None
    disk = shutil.disk_usage("/")
    rss_kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    # ru_maxrss is KiB on Linux and bytes on macOS.
    rss_mb = rss_kb / 1024 if sys.platform.startswith("linux") else rss_kb / 1024 / 1024
    return {
        "hostname": platform.node(),
        "platform": platform.platform(),
        "python": sys.version.split()[0],
        "cpu_count": os.cpu_count(),
        "load_average": load_average,
        "disk": {
            "path": "/",
            "total": disk.total,
            "used": disk.used,
            "free": disk.free,
        },
        "process_rss_mb": round(rss_mb, 1),
        "process_uptime_seconds": int(time.time() - _PROCESS_START),
    }


async def cache_info() -> dict:
    """Redis INFO reduced to the figures the monitor page shows."""
    try:
        info = await redis_client.info()
    except Exception:  # noqa: BLE001 - a down cache must not break the page
        return {"available": False}
    if not isinstance(info, dict):
        return {"available": False}
    keyspace = {
        key: value
        for key, value in info.items()
        if isinstance(key, str) and key.startswith("db")
    }
    keys = 0
    for value in keyspace.values():
        if isinstance(value, dict):
            keys += int(value.get("keys", 0))
    return {
        "available": True,
        "redis_version": info.get("redis_version"),
        "uptime_seconds": info.get("uptime_in_seconds"),
        "used_memory_human": info.get("used_memory_human"),
        "connected_clients": info.get("connected_clients"),
        "ops_per_second": info.get("instantaneous_ops_per_sec"),
        "keyspace_hits": info.get("keyspace_hits"),
        "keyspace_misses": info.get("keyspace_misses"),
        "keys": keys,
        "keyspace": keyspace,
    }

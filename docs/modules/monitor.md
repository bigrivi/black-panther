# Monitor (follow-up)

Read-only server and cache pages, RuoYi-style (`monitor:view` required).

- `GET /api/monitor/server`: hostname/platform/Python, CPU count, load
  average (where available), root-disk usage, process RSS and uptime.
  Standard library only; no new dependency.
- `GET /api/monitor/cache`: Redis INFO reduced to version, uptime, used
  memory, connected clients, ops/sec, keyspace hits/misses and key count.
  Returns `{available: false}` instead of failing when Redis is down.

The page at `/monitor` renders both as cards with a manual refresh. There is
no metrics storage or alerting; this is an operations glance, not monitoring.

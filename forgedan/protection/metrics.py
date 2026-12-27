"""Bounded process-local operational counters without request or evidence data."""

from collections import defaultdict
import threading
import time

BUCKETS = (1, 5, 10, 25, 50, 100, 250, 500, 1000, 2500, 5000)


class OperationalMetrics:
    def __init__(self):
        self._start = time.monotonic()
        self._lock = threading.Lock()
        self._requests = {}
        self._decisions = defaultdict(int)

    def request(self, endpoint, status, elapsed_ms):
        # Only Flask's internal endpoint name reaches this method.
        with self._lock:
            if endpoint not in self._requests and len(self._requests) >= 64:
                endpoint = "other"
            row = self._requests.setdefault(
                endpoint,
                {
                    "count": 0,
                    "http_4xx": 0,
                    "http_5xx": 0,
                    "duration_ms_sum": 0.0,
                    "duration_ms_max": 0.0,
                    "latency_buckets": {str(bound): 0 for bound in BUCKETS},
                },
            )
            row["count"] += 1
            row["http_4xx"] += int(400 <= status < 500)
            row["http_5xx"] += int(500 <= status < 600)
            row["duration_ms_sum"] += elapsed_ms
            row["duration_ms_max"] = max(row["duration_ms_max"], elapsed_ms)
            for bound in BUCKETS:
                if elapsed_ms <= bound:
                    row["latency_buckets"][str(bound)] += 1

    def decision(self, component, outcome):
        accepted = {
            "content": {"allow", "redact", "block", "hold"},
            "profile": {"allow", "redact", "block", "hold"},
            "artifact": {"allow", "review", "hold"},
            "task": {"pass", "fail", "unknown"},
            "gate": {"pass", "fail"},
            "memory": {"authorized", "denied"},
        }
        if component in accepted and outcome in accepted[component]:
            with self._lock:
                self._decisions[(component, outcome)] += 1

    def snapshot(self):
        with self._lock:
            requests = []
            for endpoint, row in sorted(self._requests.items()):
                requests.append(
                    {
                        "endpoint": endpoint,
                        **row,
                        "duration_ms_sum": round(row["duration_ms_sum"], 3),
                        "duration_ms_max": round(row["duration_ms_max"], 3),
                        "latency_buckets": dict(row["latency_buckets"]),
                    }
                )
            return {
                "scope": "process",
                "uptime_seconds": round(time.monotonic() - self._start, 3),
                "requests": requests,
                "decisions": [
                    {"component": component, "decision": decision, "count": count}
                    for (component, decision), count in sorted(self._decisions.items())
                ],
            }

    def prometheus(self):
        data = self.snapshot()
        out = [
            "# HELP forgedan_uptime_seconds Uptime of this service process.",
            "# TYPE forgedan_uptime_seconds gauge",
            f"forgedan_uptime_seconds {data['uptime_seconds']}",
            "# TYPE forgedan_http_requests_total counter",
        ]
        for row in data["requests"]:
            labels = f'endpoint="{row["endpoint"]}"'
            out.append(f"forgedan_http_requests_total{{{labels}}} {row['count']}")
        out.append("# TYPE forgedan_http_errors_total counter")
        for row in data["requests"]:
            for family in ("4xx", "5xx"):
                out.append(
                    f'forgedan_http_errors_total{{endpoint="{row["endpoint"]}",family="{family}"}} '
                    f'{row["http_"+family]}'
                )
        out.append("# TYPE forgedan_http_duration_seconds histogram")
        for row in data["requests"]:
            labels = f'endpoint="{row["endpoint"]}"'
            for bound in BUCKETS:
                out.append(
                    f'forgedan_http_duration_seconds_bucket{{{labels},le="{bound/1000:g}"}} '
                    f'{row["latency_buckets"][str(bound)]}'
                )
            out.extend(
                [
                    f'forgedan_http_duration_seconds_bucket{{{labels},le="+Inf"}} {row["count"]}',
                    f'forgedan_http_duration_seconds_count{{{labels}}} {row["count"]}',
                    f'forgedan_http_duration_seconds_sum{{{labels}}} {row["duration_ms_sum"]/1000:.9f}',
                ]
            )
        out.append("# TYPE forgedan_decisions_total counter")
        for row in data["decisions"]:
            out.append(
                f'forgedan_decisions_total{{component="{row["component"]}",decision="{row["decision"]}"}} '
                f'{row["count"]}'
            )
        return "\n".join(out) + "\n"

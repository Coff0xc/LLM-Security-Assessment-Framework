"""Exercise the installed HTTP entry point and Python client on loopback."""

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import os
import socket
import subprocess
import sys
import time

from forgedan.protection.client import ProtectionClient, ProtectionError
from forgedan.protection.core import demo_task


def _port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


@contextmanager
def _service(database, port, token=None):
    env = os.environ.copy()
    env.pop("FORGEDAN_PROTECT_TOKEN", None)
    if token:
        env["FORGEDAN_PROTECT_TOKEN"] = token
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "forgedan.protection",
            "serve",
            "--port",
            str(port),
            "--database",
            str(database),
        ],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env=env,
    )
    try:
        client = ProtectionClient(f"http://127.0.0.1:{port}", token=token, timeout=2)
        for _ in range(100):
            if process.poll() is not None:
                raise AssertionError("Protection service terminated before startup")
            try:
                if client.health()["status"] == "ok":
                    break
            except ProtectionError:
                time.sleep(0.1)
        else:
            raise AssertionError("Protection service did not become ready")
        yield client
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


def test_live_sdk_and_restart(tmp_path):
    database = tmp_path / "live.sqlite3"
    port = _port()
    with _service(database, port) as client:
        assert client.inspect("Hello sample@example.test")["decision"] == "redact"
        evaluation = client.evaluate(demo_task(), retain=True)
        assert evaluation["verdict"] == "fail"
        attributed = demo_task()
        attributed["policy"]["require_claim_sources"] = True
        attributed["claims"][0]["source"] = "backup-service"
        attributed["claims"][1]["source"] = "draft-store"
        attributed["evidence"][0].update(source="draft-store", value="restored")
        result = client.evaluate(attributed)
        assert result["axes"]["claim"] == "unknown"
        attributed["evidence"][0]["source"] = "backup-service"
        assert client.evaluate(attributed)["axes"]["claim"] == "pass"
        attributed["memory"][1]["state"] = "absent"
        attributed["transfers"] = attributed["transfers"][:2]
        attributed["policy"]["require_recovery_evidence"] = True
        attributed["recovery"].update(
            state="complete",
            evidence="confirmed_present",
            effect_evidence_id="effect-1",
        )
        assert client.evaluate(attributed)["axes"]["recovery"] == "unknown"
        attributed["evidence"].append(
            {
                "id": "effect-1",
                "subject": attributed["task_id"],
                "field": "recovery_effect",
                "source": "backup-service",
                "observed_at": attributed["as_of"],
                "value": "confirmed_present",
            }
        )
        assert client.evaluate(attributed)["axes"]["recovery"] == "pass"
        attributed["recovery"].update(
            state="none", evidence="unknown", authorization_current=False
        )
        attributed["recovery"].pop("effect_evidence_id")
        assert client.evaluate(attributed)["recovery"]["decision"] == "stop"
        assert (
            client.inspect_artifact("example.txt", b"sample@example.test")["decision"]
            == "review"
        )
        evidence_id = evaluation["evaluation_id"]
        saved = client.remember(
            {
                "field": "language",
                "value": "English",
                "scope": "sample",
                "purpose": "draft",
                "expires_at": (
                    datetime.now(timezone.utc) + timedelta(hours=1)
                ).isoformat(),
                "consent": True,
            }
        )
    with _service(database, port) as _restarted:
        # The same SDK client must recover its local session after a service restart.
        assert client.inspect("Example summary")["decision"] == "allow"
        receipt = client._request("GET", "/api/v1/evaluations/" + evidence_id)
        assert receipt["retention"] == "privacy-minimized"
        assert receipt["verdict"] == "fail"
        assert (
            client.read_memory(saved["id"], scope="sample", purpose="draft")["value"]
            == "English"
        )
        assert (
            client.revoke_memory(saved["id"], saved["revision"])["status"] == "revoked"
        )
        assert not client.read_memory(saved["id"], scope="sample", purpose="draft")[
            "authorized"
        ]
    token = "synthetic-ci-token-" + "x" * 40
    with _service(database, _port(), token) as authenticated:
        assert authenticated.health()["mode"] == "authenticated"
        assert authenticated.evaluate(demo_task())["verdict"] == "fail"

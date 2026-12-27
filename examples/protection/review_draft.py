"""Exercise the application client on synthetic data with a running local service."""
import os

from forgedan.protection.client import ProtectionClient, ProtectionError
from forgedan.protection.core import demo_task


def main():
    client = ProtectionClient(
        os.environ.get("FORGEDAN_PROTECT_URL", "http://127.0.0.1:8765"),
        token=os.environ.get("FORGEDAN_PROTECT_TOKEN"),
    )
    try:
        print("Service", client.health()["mode"])
        result = client.inspect("Please contact sample@example.test for the synthetic draft.")
        print("Content decision", result["decision"])
        if result.get("release_text") is not None:
            print("Reviewed candidate", result["release_text"])
        evaluation = client.evaluate(demo_task(), retain=False)
        print("Task verdict", evaluation["verdict"])
        print("Recovery guidance", evaluation["recovery"]["decision"])
    except ProtectionError as exc:
        print(f"Review paused: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

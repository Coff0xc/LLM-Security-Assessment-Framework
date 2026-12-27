"""Demonstrate a pinned policy at a text-only model boundary using fictional data."""
from forgedan.protection.client import ProtectionClient, ProtectionError
from forgedan.protection.gateway import GuardedTextExchange
import os


def main():
    client = ProtectionClient(
        os.environ.get("FORGEDAN_PROTECT_URL", "http://127.0.0.1:8765"),
        token=os.environ.get("FORGEDAN_PROTECT_TOKEN"),
    )
    profile = client.create_profile(
        "Synthetic deployment example",
        {"mode": "redact", "blocked_kinds": ["secret"], "custom_terms": ["Fictional Project Atlas"]},
        description="Temporary local example",
    )
    try:
        guard = GuardedTextExchange(client.profile_inspector(profile["id"], profile["revision"]))
        result = guard.run("Write a meeting summary.", lambda _text: "The draft is ready for review.")
        print("Allowed example:", result["status"], result["response"])
        blocked = guard.run("Password: fictional-only", lambda _text: "This callable must not run.")
        assert not blocked["model_invoked"]
        print("Restricted example:", blocked["status"])
        gate = client.gate([
            {"id": "normal", "kind": "content", "input": {"text": "Draft update"},
             "expected": "pass", "expected_decision": "allow"},
            {"id": "private", "kind": "content", "input": {"text": "Fictional Project Atlas"},
             "expected": "fail", "expected_decision": "redact"},
        ], profile_id=profile["id"], revision=profile["revision"])
        print("Release gate:", gate["verdict"], gate["profile"]["digest"])
        return 0 if gate["passed"] else 3
    finally:
        # Remove only the profile created by this example, using its own revision.
        client.delete_profile(profile["id"], profile["revision"])


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ProtectionError as error:
        print("Review paused:", error)
        raise SystemExit(2)

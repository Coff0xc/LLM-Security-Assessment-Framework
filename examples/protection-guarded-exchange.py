"""Exercise the real service with a synthetic, application-owned model callback."""

import argparse
import json
import os

from forgedan.protection.client import ProtectionClient
from forgedan.protection.gateway import TextChunk


def summary(name, result):
    after = result["output_review"]
    return {
        "scenario": name,
        "outcome": result["status"],
        "input_decision": result["input_review"]["decision"],
        "model_invoked": result["model_invoked"],
        "output_decision": after["decision"] if after else None,
        "response_delivered": result["response"] is not None,
    }


def synthetic_model(_):
    """Host callback placeholder. Substitute the application's actual model call."""
    return "Ordinary example draft."


def synthetic_stream(_):
    """A provider adapter emits final only for a successful text completion."""
    yield TextChunk("Synthetic reply for sample@")
    yield TextChunk("example.test", final=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", default="http://127.0.0.1:8765")
    args = parser.parse_args()
    client = ProtectionClient(
        args.origin, token=os.environ.get("FORGEDAN_PROTECT_TOKEN") or None
    )
    profile = client.create_profile(
        "Synthetic exchange demonstration", {"mode": "redact"}
    )
    try:
        guard = client.guarded_text_exchange(
            profile["id"], profile["revision"], expected_digest=profile["digest"]
        )
        results = [
            summary("ordinary", guard.run("Write an ordinary draft", synthetic_model)),
            summary(
                "sensitive_input",
                guard.run("Contact sample@example.test", synthetic_model),
            ),
            summary(
                "sensitive_output",
                guard.run("Write a draft", lambda _: "Reply for sample@example.test"),
            ),
            summary(
                "sensitive_stream", guard.run_stream("Write a draft", synthetic_stream)
            ),
        ]
        print(json.dumps(results, indent=2))
        expected = [
            ("released", True, True),
            ("review_required", False, False),
            ("review_required", True, False),
            ("review_required", True, False),
        ]
        assert [
            (item["outcome"], item["model_invoked"], item["response_delivered"])
            for item in results
        ] == expected
    finally:
        client.delete_profile(profile["id"], profile["revision"])


if __name__ == "__main__":
    main()

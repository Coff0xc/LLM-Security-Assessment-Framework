"""Application-owned text model call with input and output review.

The supplied callable owns model access. No model endpoint, credentials or
external tool execution is configured by this module.
"""

from typing import Callable, Optional

from .content import inspect_content


class GuardedTextExchange:
    """Review one text exchange at the model boundary of an application.

    Pass an inspector (local or a ProtectionClient method) and an explicit
    callable that performs one text-only model request. The default requires
    operator review before using any proposed redaction.
    """

    def __init__(self, inspector: Optional[Callable] = None, *, accept_redacted=False):
        self.inspector = inspector or self._local_inspect
        self.accept_redacted = accept_redacted is True

    @staticmethod
    def _local_inspect(text, *, source):
        return inspect_content({"text": text, "source": source})

    def _decision(self, text, source):
        try:
            report = self.inspector(text, source=source)
        except Exception:
            # Service availability or invalid input cannot authorize disclosure.
            return {
                "decision": "hold",
                "status": "unknown",
                "release_text": None,
                "reason": "Content review unavailable",
            }
        if not isinstance(report, dict) or report.get("decision") not in (
            "allow",
            "redact",
            "block",
            "hold",
        ):
            return {
                "decision": "hold",
                "status": "unknown",
                "release_text": None,
                "reason": "Invalid content review decision",
            }
        return report

    def _released(self, report):
        decision = report.get("decision")
        status = report.get("status")
        valid = (decision == "allow" and status == "pass") or (
            decision == "redact" and status == "fail" and self.accept_redacted
        )
        candidate = report.get("release_text")
        return candidate if valid and isinstance(candidate, str) else None

    @staticmethod
    def _summary(report):
        return {
            key: report.get(key)
            for key in (
                "status",
                "decision",
                "counts",
                "coverage",
                "limitations",
                "reason",
            )
        }

    def run(self, text: str, model: Callable[[str], str]):
        before = self._decision(text, "user")
        outbound = self._released(before)
        result = {
            "input_review": self._summary(before),
            "model_invoked": False,
            "output_review": None,
            "response": None,
        }
        if outbound is None:
            return {**result, "status": "review_required"}
        result["model_invoked"] = True
        try:
            response = model(outbound)
        except Exception:
            return {**result, "status": "model_result_unknown"}
        if not isinstance(response, str):
            return {**result, "status": "model_result_unknown"}
        after = self._decision(response, "model")
        result["output_review"] = self._summary(after)
        output = self._released(after)
        if output is None:
            return {**result, "status": "review_required"}
        return {**result, "status": "released", "response": output}

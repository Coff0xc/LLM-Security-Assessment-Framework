"""Application-owned text model call with input and output review.

The supplied callable owns model access. No model endpoint, credentials or
external tool execution is configured by this module.
"""

from dataclasses import dataclass
from typing import Callable, Optional

from .content import MAX_CHUNKS, MAX_TEXT_CHARS, _SOURCE_TYPES, inspect_content


@dataclass(frozen=True)
class TextChunk:
    """One provider text event, with an explicit normal-completion marker."""

    text: str
    final: bool = False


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

    @staticmethod
    def _hold(reason):
        return {
            "decision": "hold",
            "status": "unknown",
            "release_text": None,
            "reason": reason,
        }

    def _decision(self, text, source):
        if not isinstance(source, str) or source not in _SOURCE_TYPES:
            return self._hold("Invalid content source")
        if not isinstance(text, str) or len(text) > MAX_TEXT_CHARS:
            return self._hold("Invalid or oversized content")
        try:
            report = self.inspector(text, source=source)
        except Exception:
            # Service availability or invalid input cannot authorize disclosure.
            return self._hold("Content review unavailable")
        decisions = {
            "allow": "pass",
            "redact": "fail",
            "block": "fail",
            "hold": "unknown",
        }
        if (
            not isinstance(report, dict)
            or not isinstance(report.get("decision"), str)
            or report["decision"] not in decisions
            or report.get("status") != decisions[report["decision"]]
        ):
            return self._hold("Invalid content review decision")
        if report["decision"] in ("allow", "redact"):
            coverage = report.get("coverage")
            candidate = report.get("release_text")
            if (
                not isinstance(coverage, dict)
                or coverage.get("source") != source
                or coverage.get("final") is not True
                or coverage.get("complete") is not True
                or report.get("input_chars") != len(text)
                or not isinstance(candidate, str)
                or report.get("redacted_text") != candidate
                or (report["decision"] == "allow" and candidate != text)
            ):
                return self._hold("Incomplete or inconsistent content review")
        elif (
            report.get("release_text") is not None
            or report.get("redacted_text") is not None
        ):
            return self._hold("Invalid content review decision")
        return report

    def _released(self, report):
        decision = report.get("decision")
        if decision == "allow" or (decision == "redact" and self.accept_redacted):
            return report.get("release_text")
        return None

    @staticmethod
    def _summary(report):
        summary = {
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
        if "profile" in report:
            summary["profile"] = report["profile"]
        return summary

    @staticmethod
    def _complete_text(response):
        if isinstance(response, str) and len(response) <= MAX_TEXT_CHARS:
            return response
        return None

    @staticmethod
    def _complete_stream(response):
        chunks = []
        size = 0
        final = False
        iterator = iter(response)
        try:
            for event in iterator:
                if (
                    final
                    or not isinstance(event, TextChunk)
                    or not isinstance(event.text, str)
                    or type(event.final) is not bool
                    or len(chunks) == MAX_CHUNKS
                ):
                    return None
                size += len(event.text)
                if size > MAX_TEXT_CHARS:
                    return None
                chunks.append(event.text)
                final = event.final
            return "".join(chunks) if final else None
        finally:
            # Rejecting a stream early should release the host iterator.
            close = getattr(iterator, "close", None)
            if callable(close):
                close()

    def _run(self, text, model, collect, source):
        before = self._decision(text, source)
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
            response = collect(model(outbound))
        except Exception:
            response = None
        if response is None:
            result["output_review"] = self._summary(
                self._hold("Model output did not complete normally")
            )
            return {**result, "status": "model_result_unknown"}
        after = self._decision(response, "model")
        result["output_review"] = self._summary(after)
        output = self._released(after)
        if output is None:
            return {**result, "status": "review_required"}
        return {**result, "status": "released", "response": output}

    def run(self, text: str, model: Callable[[str], str], *, source="user"):
        """Inspect complete input, call the model once, and inspect complete output."""
        return self._run(text, model, self._complete_text, source)

    def run_stream(self, text: str, model: Callable, *, source="user"):
        """Buffer bounded TextChunk events until marked final and exhausted.

        Partial output is never released. The application maps the provider's
        successful text completion to a final event and configures its timeout.
        """
        return self._run(text, model, self._complete_stream, source)

"""Unambiguous JSON decoding for policy, evidence and release fixture input."""

import json
from math import isfinite


def _unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("Duplicate JSON object key")
        obj[key] = value
    return obj


def _finite_number(raw):
    value = float(raw)
    if not isfinite(value):
        raise ValueError("JSON numbers must be finite")
    return value


def _reject_constant(_):
    raise ValueError("JSON numbers must be finite")


def strict_loads(data):
    """Reject duplicate keys and non-finite values instead of silently normalizing them."""
    try:
        return json.loads(
            data,
            object_pairs_hook=_unique_object,
            parse_float=_finite_number,
            parse_constant=_reject_constant,
        )
    except (json.JSONDecodeError, UnicodeError):
        raise ValueError("Invalid JSON input") from None

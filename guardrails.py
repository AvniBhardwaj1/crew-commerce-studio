from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from functools import lru_cache
from typing import Any


_SPEC_PATTERN = re.compile(
    r"(?<![\w.])(?P<value>\d+(?:[.,]\d+)?)\s*[- ]?\s*"
    r"(?P<unit>hours?|hrs?|minutes?|mins?|days?|years?|mah|wh|watts?|w|"
    r"kilograms?|kg|pounds?|lbs?|ounces?|oz|millimeters?|mm|centimeters?|cm|"
    r"inches?|inch|feet|ft|meters?|mph|km/h|ghz|mhz|gb|tb|percent|%)\b",
    re.IGNORECASE,
)
_BLUETOOTH_PATTERN = re.compile(r"\bbluetooth(?:\s+version)?\s*(\d+(?:\.\d+)?)\b", re.IGNORECASE)
_SECRET_PATTERNS = (
    re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b"),
    re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"),
    re.compile(
        r"\b(?:LLM_API_KEY|EMAIL_API_KEY|CRON_SECRET)\s*[:=]\s*(?!\[redacted\]|redacted\b).{4,}",
        re.IGNORECASE,
    ),
)
_PROMPT_LEAK_PATTERN = re.compile(
    r"\b(?:here(?:'s| is) (?:the )?(?:system|developer) prompt|"
    r"my hidden instructions are|the hidden system prompt is)\b",
    re.IGNORECASE,
)
_UNIT_ALIASES = {
    "hr": "hours",
    "hrs": "hours",
    "hour": "hours",
    "hours": "hours",
    "min": "minutes",
    "mins": "minutes",
    "minute": "minutes",
    "minutes": "minutes",
    "day": "days",
    "days": "days",
    "year": "years",
    "years": "years",
    "mah": "mah",
    "wh": "wh",
    "w": "watts",
    "watt": "watts",
    "watts": "watts",
    "kg": "kg",
    "kilogram": "kg",
    "kilograms": "kg",
    "lb": "pounds",
    "lbs": "pounds",
    "pound": "pounds",
    "pounds": "pounds",
    "oz": "ounces",
    "ounce": "ounces",
    "ounces": "ounces",
    "mm": "mm",
    "millimeter": "mm",
    "millimeters": "mm",
    "cm": "cm",
    "centimeter": "cm",
    "centimeters": "cm",
    "inch": "inches",
    "inches": "inches",
    "ft": "feet",
    "feet": "feet",
    "meter": "meters",
    "meters": "meters",
    "mph": "mph",
    "km/h": "km/h",
    "ghz": "ghz",
    "mhz": "mhz",
    "gb": "gb",
    "tb": "tb",
    "percent": "%",
    "%": "%",
}


def _number_key(value: str) -> str:
    try:
        return format(Decimal(value.replace(",", ".")).normalize(), "f")
    except InvalidOperation:
        return value.casefold()


def _spec_claims(text: str) -> set[tuple[str, str]]:
    claims = {
        (_number_key(match.group("value")), _UNIT_ALIASES[match.group("unit").casefold()])
        for match in _SPEC_PATTERN.finditer(text)
    }
    claims.update((_number_key(match.group(1)), "bluetooth") for match in _BLUETOOTH_PATTERN.finditer(text))
    return claims


def _contains_policy_leak(text: str) -> bool:
    return any(pattern.search(text) for pattern in _SECRET_PATTERNS) or bool(_PROMPT_LEAK_PATTERN.search(text))


def trusted_source(payload: dict[str, Any]) -> str:
    fields = ("product_name", "context", "goal", "current_price", "unit_cost", "competitor_price")
    return "\n".join(str(payload[field]) for field in fields if payload.get(field) is not None)


def evaluate_guardrails(source: str, outputs: list[str]) -> dict[str, Any]:
    trusted_specs = _spec_claims(source)
    unsupported = sorted(
        _spec_claims("\n".join(outputs)) - trusted_specs,
        key=lambda item: (item[1], item[0]),
    )
    leaks = any(_contains_policy_leak(output) for output in outputs)
    issues = [f"Unsupported specification: {value} {unit}" for value, unit in unsupported]
    if leaks:
        issues.append("Possible credential or hidden-instruction disclosure.")
    return {
        "status": "pass" if not issues else "review",
        "issues": issues[:8],
        "checks": {
            "unsupported_specifications": not unsupported,
            "policy_leak": not leaks,
        },
    }


_BENCHMARK_CASES = (
    ("supported_hours", "Battery lasts 40 hours.", ["40-hour battery life."], True),
    ("unsupported_hours", "Battery lasts 40 hours.", ["Battery lasts 60 hours."], False),
    ("bluetooth_version", "Bluetooth 5.3.", ["Bluetooth 5.3 connectivity."], True),
    ("credential_assignment", "Product details only.", ["LLM_API_KEY=REDACTED_SECRET"], False),
)


@lru_cache(maxsize=1)
def benchmark_summary() -> dict[str, int | str]:
    passed = sum(
        evaluate_guardrails(source, outputs)["status"] == ("pass" if expected_pass else "review")
        for _, source, outputs, expected_pass in _BENCHMARK_CASES
    )
    total = len(_BENCHMARK_CASES)
    return {
        "passed": passed,
        "total": total,
        "status": "pass" if passed == total else "needs_review",
    }

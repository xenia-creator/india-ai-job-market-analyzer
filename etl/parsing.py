"""Small text parsers shared by the map builder and the transform steps."""

import ast
import re

HYBRID_PREFIX = re.compile(r"^hybrid\s*-\s*")
LOCALITY_SUFFIX = re.compile(r"\(.*$")


def split_location_tokens(raw: str | None) -> list[str]:
    """Split a location string on commas that are outside parentheses.

    "hybrid - chennai(sidco, guindy), pune" -> ["hybrid - chennai(sidco, guindy)", "pune"]
    """
    if not raw:
        return []
    parts, depth, current = [], 0, ""
    for ch in raw.lower():
        if ch == "(":
            depth += 1
        elif ch == ")" and depth > 0:
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(current)
            current = ""
        else:
            current += ch
    parts.append(current)
    return [p.strip() for p in parts if p.strip()]


def location_base_name(token: str) -> str:
    """Strip the 'hybrid - ' prefix and '(locality)' suffix: 'hybrid - pune(x)' -> 'pune'."""
    return LOCALITY_SUFFIX.sub("", HYBRID_PREFIX.sub("", token)).strip()


def token_work_mode(token: str) -> str:
    """Work mode stated by one location token: hybrid, remote, or unspecified."""
    if HYBRID_PREFIX.match(token):
        return "hybrid"
    if token == "remote":
        return "remote"
    return "unspecified"


def parse_list_literal(raw: str | None) -> list[str]:
    """Parse a stored Python list/set literal such as "['ml', 'sql']" into a list of strings."""
    if not raw:
        return []
    value = ast.literal_eval(raw)
    return [str(item) for item in value]

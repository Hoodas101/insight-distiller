"""Shared, conservative checks for source locators. No network requests are made."""
import ipaddress
import re
from urllib.parse import urlsplit

_RESERVED_HOSTS = {"localhost", "example.com", "example.org", "example.net"}
_RESERVED_SUFFIXES = (
    ".invalid", ".example", ".test", ".localhost", ".local", ".internal",
    ".private", ".intranet", ".lan", ".home", ".corp",
)


def is_public_http_url(value):
    """Return whether value has a plausible public HTTP(S) locator shape.

    This is only a format/safety check: it does not resolve DNS, fetch the page,
    or establish that the source exists or supports a claim.
    """
    if not isinstance(value, str) or not value or any(ch.isspace() or ord(ch) < 32 for ch in value):
        return False
    try:
        parsed = urlsplit(value)
        host = (parsed.hostname or "").lower().rstrip(".")
        _ = parsed.port  # Also rejects malformed and out-of-range ports.
        if parsed.scheme.lower() not in {"http", "https"} or not host:
            return False
        if parsed.username is not None or parsed.password is not None:
            return False
        if host in _RESERVED_HOSTS or host.endswith(_RESERVED_SUFFIXES):
            return False
        try:
            return ipaddress.ip_address(host).is_global
        except ValueError:
            if re.fullmatch(r"[0-9.]+", host):
                return False
            ascii_host = host.encode("idna").decode("ascii")
            labels = ascii_host.split(".")
            if len(labels) < 2 or len(ascii_host) > 253 or any(
                not label or len(label) > 63 or label.startswith("-") or label.endswith("-")
                or not re.fullmatch(r"[a-z0-9-]+", label)
                for label in labels
            ):
                return False
            return True
    except (ValueError, TypeError, UnicodeError):
        return False

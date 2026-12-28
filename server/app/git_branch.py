"""Validate branch names and board git remote URLs (storage only — the server never fetches them)."""

from __future__ import annotations

import ipaddress
import re
from urllib.parse import urlparse

from app.errors import InvalidBranch, InvalidRemote
from app.limits import GIT_REMOTE_MAX

# A single git ref (no leading slash, no '..', no spaces). Examples: feat/sl-38, main.
_BRANCH = re.compile(r"^(?!/)(?!.*(?:\.\.|@{|//))[A-Za-z0-9][A-Za-z0-9._/-]{0,198}[A-Za-z0-9]$")

# Carrier-grade NAT — not always covered by ipaddress.is_private.
_BLOCKED_NETS = (
    ipaddress.ip_network("100.64.0.0/10"),
    ipaddress.ip_network("0.0.0.0/8"),
)
_BLOCKED_NAMES = frozenset({"localhost", "metadata", "metadata.google.internal"})


def check_branch_name(name: str) -> None:
    """Refuse names git would not accept as a branch. Empty is allowed (clears the field)."""
    if not name:
        return
    if name.endswith(".lock") or not _BRANCH.fullmatch(name):
        raise InvalidBranch()


def validate_git_remote(remote: str) -> str:
    """Accept only https:// remotes whose host is not a private, loopback, or metadata literal.

    Used when *storing* a board remote for monitoring. The server never fetches the remote
    and never resolves DNS. Literal blocked addresses and localhost/metadata names are refused.
    """
    value = (remote or "").strip()
    if len(value) > GIT_REMOTE_MAX:
        raise InvalidRemote(f"Git remote must be at most {GIT_REMOTE_MAX} characters.")
    if not value:
        raise InvalidRemote("Git remote must be an https:// URL.")
    if value.startswith(("http://", "ssh://", "git@", "file:", "git://")):
        raise InvalidRemote("Git remote must be an https:// URL (http, ssh, and git@ are not allowed).")
    if not value.startswith("https://"):
        raise InvalidRemote("Git remote must be an https:// URL.")

    parsed = urlparse(value)
    host = parsed.hostname
    if parsed.scheme != "https" or not host or not parsed.path or parsed.path == "/":
        raise InvalidRemote("Git remote must be an https:// URL with a host and path.")
    if parsed.username is not None or parsed.password is not None:
        raise InvalidRemote("Git remote must not include credentials in the URL.")

    _assert_public_host(host)
    return value


def _assert_public_host(host: str) -> None:
    """Reject literal blocked IPs and localhost/metadata hostnames. Other names are stored as-is."""
    name = host.rstrip(".").lower()
    if name in _BLOCKED_NAMES or name.endswith(".localhost"):
        raise InvalidRemote("Git remote must not point at a private, loopback, or link-local address.")
    try:
        literal = ipaddress.ip_address(host)
    except ValueError:
        return
    if _is_blocked_ip(literal):
        raise InvalidRemote("Git remote must not point at a private, loopback, or link-local address.")


def _is_blocked_ip(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    ):
        return True
    return any(ip in net for net in _BLOCKED_NETS)

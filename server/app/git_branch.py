"""Validate branch names and board git remote URLs (SSRF-safe storage only — no network verification)."""

from __future__ import annotations

import ipaddress
import re
import socket
from urllib.parse import urlparse

from app.models import AppError

# A single git ref (no leading slash, no '..', no spaces). Examples: feat/sl-38, main.
_BRANCH = re.compile(r"^(?!/)(?!.*(?:\.\.|@{|//))[A-Za-z0-9][A-Za-z0-9._/-]{0,198}[A-Za-z0-9]$")

# Carrier-grade NAT — not always covered by ipaddress.is_private.
_BLOCKED_NETS = (
    ipaddress.ip_network("100.64.0.0/10"),
    ipaddress.ip_network("0.0.0.0/8"),
)


def check_branch_name(name: str) -> None:
    """Refuse names git would not accept as a branch. Empty is allowed (clears the field)."""
    if not name:
        return
    if name.endswith(".lock") or not _BRANCH.fullmatch(name):
        raise AppError(
            "invalid_branch",
            "Branch must be a git ref: letters, digits, '/', '-', '_'; no spaces or '..'.",
            400,
        )


def validate_git_remote(remote: str) -> str:
    """Accept only https:// remotes whose host is not private/loopback/metadata.

    Used when *storing* a board remote for monitoring. The server never fetches the remote;
    this still blocks storing SSRF-shaped URLs (literal or DNS-resolved).
    """
    value = (remote or "").strip()
    if not value:
        raise AppError("invalid_remote", "Git remote must be an https:// URL.", 400)
    if value.startswith(("http://", "ssh://", "git@", "file:", "git://")):
        raise AppError(
            "invalid_remote",
            "Git remote must be an https:// URL (http, ssh, and git@ are not allowed).",
            400,
        )
    if not value.startswith("https://"):
        raise AppError("invalid_remote", "Git remote must be an https:// URL.", 400)

    parsed = urlparse(value)
    host = parsed.hostname
    if parsed.scheme != "https" or not host or not parsed.path or parsed.path == "/":
        raise AppError("invalid_remote", "Git remote must be an https:// URL with a host and path.", 400)
    if parsed.username is not None or parsed.password is not None:
        raise AppError("invalid_remote", "Git remote must not include credentials in the URL.", 400)

    _assert_public_host(host)
    return value


def _assert_public_host(host: str) -> None:
    """Reject hosts that are, or resolve to, private / loopback / link-local / metadata addresses."""
    try:
        literal = ipaddress.ip_address(host)
    except ValueError:
        literal = None
    if literal is not None:
        if _is_blocked_ip(literal):
            raise AppError(
                "invalid_remote",
                "Git remote must not point at a private, loopback, or link-local address.",
                400,
            )
        return

    try:
        infos = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except socket.gaierror as error:
        raise AppError("invalid_remote", "Could not resolve git remote host.", 400) from error
    if not infos:
        raise AppError("invalid_remote", "Could not resolve git remote host.", 400)
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if _is_blocked_ip(ip):
            raise AppError(
                "invalid_remote",
                "Git remote host resolves to a private, loopback, or link-local address.",
                400,
            )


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

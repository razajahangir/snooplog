"""Client address for rate limits. Prefer Cloudflare's connecting IP."""

import ipaddress

from starlette.requests import Request


def client_ip(request: Request) -> str:
    """The caller IP. A valid `CF-Connecting-IP` wins; otherwise the socket peer.

    `X-Forwarded-For` is ignored because any client can set it.
    """
    forwarded = request.headers.get("cf-connecting-ip", "").strip()
    if _is_ip(forwarded):
        return forwarded
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def _is_ip(value: str) -> bool:
    if not value:
        return False
    try:
        ipaddress.ip_address(value)
    except ValueError:
        return False
    return True

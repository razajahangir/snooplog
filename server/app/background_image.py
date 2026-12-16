"""Validate board background images before they are stored (CSS/url injection defense)."""

from __future__ import annotations

import re

from app.models import AppError

# Frontend interpolates into CSS url("..."); only allow safe data-URLs of common image types.
_DATA_IMAGE = re.compile(
    r"^data:image/(png|jpeg|jpg|webp|gif);base64,[A-Za-z0-9+/=\s]+$",
    re.IGNORECASE,
)
MAX_BACKGROUND_IMAGE_CHARS = 2_000_000


def validate_background_image(value: str | None) -> str | None:
    """Return a cleaned data-URL, or None to clear. Rejects CSS breakout and non-image schemes."""
    if value is None:
        return None
    text = value.strip()
    if not text:
        return None
    if '"' in text or "'" in text or "\x00" in text or "\n" in text or "\r" in text:
        raise AppError("invalid_background", "Background image must be a plain data:image URL.", 400)
    if len(text) > MAX_BACKGROUND_IMAGE_CHARS:
        raise AppError(
            "too_long",
            f"Background image must be at most {MAX_BACKGROUND_IMAGE_CHARS} characters.",
            400,
        )
    if not _DATA_IMAGE.fullmatch(text):
        raise AppError(
            "invalid_background",
            "Background image must be a data:image/(png|jpeg|webp|gif);base64,... URL.",
            400,
        )
    return text

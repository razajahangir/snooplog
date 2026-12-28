"""Google email verification must be the boolean True."""

import pytest

from app.auth.errors import EmailUnverified
from app.auth.service import require_verified_email


def test_verified_email_must_be_exactly_true() -> None:
    require_verified_email(True)
    for value in (False, None, "true", 1, "True"):
        with pytest.raises(EmailUnverified):
            require_verified_email(value)

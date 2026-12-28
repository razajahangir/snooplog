"""Stream failures. The cap lives on the shared TooManyStreams error."""

from app.errors import TooManyStreams

__all__ = ["TooManyStreams"]

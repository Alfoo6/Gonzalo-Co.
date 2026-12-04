from datetime import UTC, timedelta

from sqlalchemy import BigInteger
from sqlalchemy.types import TypeDecorator

from ..time_utils import EPOCH


class UTCInstant(TypeDecorator):
    """Instant conscient de zona, persistit com a microsegons enters UTC."""

    impl = BigInteger
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("UTCInstant exigeix un datetime amb zona horària")
        delta = value.astimezone(UTC) - EPOCH
        return (delta.days * 86400 + delta.seconds) * 1_000_000 + delta.microseconds

    def process_result_value(self, value, dialect):
        return None if value is None else EPOCH + timedelta(microseconds=value)

from datetime import date, datetime, time
from decimal import Decimal
from typing import Any
from uuid import UUID


def dump(value: Any) -> Any:
    if value is None:
        return None
    if hasattr(value, "items") and not isinstance(value, dict):
        value = dict(value)
    if isinstance(value, dict):
        return {key: dump(item) for key, item in value.items()}
    if isinstance(value, list):
        return [dump(item) for item in value]
    if isinstance(value, tuple):
        return [dump(item) for item in value]
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, time):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    return value

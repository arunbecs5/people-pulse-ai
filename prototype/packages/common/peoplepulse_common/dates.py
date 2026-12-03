from datetime import date, timedelta
from decimal import Decimal


def count_leave_days(start: date, end: date, holidays: set[date] | None = None) -> Decimal:
    if end < start:
        return Decimal(0)
    skipped = holidays or set()
    cursor = start
    days = 0
    while cursor <= end:
        if cursor.weekday() < 5 and cursor not in skipped:
            days += 1
        cursor += timedelta(days=1)
    return Decimal(days)

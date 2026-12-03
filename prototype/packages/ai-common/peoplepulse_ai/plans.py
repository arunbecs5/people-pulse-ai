from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from typing import Any

from peoplepulse_sdk.contracts import ActionPlan


def _first_type_id(types: Any) -> str | None:
    rows = types if isinstance(types, list) else []
    for row in rows:
        if isinstance(row, dict) and row.get("id"):
            code = str(row.get("code") or row.get("name") or "").lower()
            if "annual" in code or "casual" in code or "earned" in code:
                return str(row["id"])
    for row in rows:
        if isinstance(row, dict) and row.get("id"):
            return str(row["id"])
    return None


def parse_iso_dates(message: str, today: date | None = None) -> tuple[date | None, date | None]:
    today = today or date.today()
    text = (message or "").lower()
    found = [date.fromisoformat(item) for item in re.findall(r"\d{4}-\d{2}-\d{2}", text)]
    if len(found) >= 2:
        return found[0], found[1]
    if len(found) == 1:
        return found[0], found[0]
    if "day after tomorrow" in text:
        value = today + timedelta(days=2)
        return value, value
    if "tomorrow" in text:
        value = today + timedelta(days=1)
        return value, value
    if "next monday" in text:
        days = (7 - today.weekday()) % 7 or 7
        value = today + timedelta(days=days)
        return value, value
    if "yesterday" in text:
        value = today - timedelta(days=1)
        return value, value
    return None, None


def wants_leave_write(message: str) -> bool:
    text = (message or "").lower()
    return any(phrase in text for phrase in ("apply leave", "apply for leave", "request leave", "book leave", "take leave"))


def wants_interview_schedule(message: str) -> bool:
    text = (message or "").lower()
    return any(phrase in text for phrase in ("schedule interview", "schedule an interview", "book an interview", "schedule a round", "set up an interview"))


def _rows(payload: Any) -> list[dict]:
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if isinstance(payload, dict):
        for key in ("items", "matches", "data", "results"):
            value = payload.get(key)
            if isinstance(value, list):
                return [item for item in value if isinstance(item, dict)]
        return [payload]
    return []


def _match_named(message: str, rows: list[dict], keys: tuple[str, ...]) -> dict | None:
    text = (message or "").lower()
    for row in rows:
        for key in keys:
            value = str(row.get(key) or "").strip().lower()
            if value and value in text:
                return row
            first = value.split(" ")[0] if value else ""
            if first and len(first) > 2 and first in text:
                return row
    return rows[0] if len(rows) == 1 else None


def parse_when(message: str, today: date | None = None) -> datetime | None:
    today = today or date.today()
    text = message or ""
    stamp = re.search(r"(\d{4}-\d{2}-\d{2})[ T](\d{1,2}:\d{2})", text)
    if stamp:
        return datetime.fromisoformat(f"{stamp.group(1)}T{stamp.group(2)}:00" if len(stamp.group(2)) <= 5 else f"{stamp.group(1)}T{stamp.group(2)}")
    start, _end = parse_iso_dates(text, today)
    hour = 10
    clock = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b", text.lower())
    if clock:
        hour = int(clock.group(1))
        if clock.group(3) == "pm" and hour < 12:
            hour += 12
        if clock.group(3) == "am" and hour == 12:
            hour = 0
        minute = int(clock.group(2) or 0)
        day = start or (today + timedelta(days=1) if "tomorrow" in text.lower() else today)
        return datetime.combine(day, datetime.min.time()).replace(hour=hour, minute=minute)
    if start:
        return datetime.combine(start, datetime.min.time()).replace(hour=10, minute=0)
    if "tomorrow" in text.lower():
        return datetime.combine(today + timedelta(days=1), datetime.min.time()).replace(hour=10, minute=0)
    return None


def interview_plan(message: str, applications: Any, people: Any, today: date | None = None) -> ActionPlan | None:
    if not wants_interview_schedule(message):
        return None
    application = _match_named(message, _rows(applications), ("full_name", "title"))
    if application is None or not application.get("id"):
        return None
    start = parse_when(message, today) or datetime.combine((today or date.today()) + timedelta(days=1), datetime.min.time()).replace(hour=10)
    end = start + timedelta(hours=1)
    text = (message or "").lower()
    round_name = "Technical"
    for name in ("screening", "technical", "hr", "manager", "panel"):
        if name in text:
            round_name = name.title()
            break
    interviewer = _match_named(message, _rows(people), ("first_name", "last_name", "work_email"))
    interviewer_ids = [str(interviewer["id"])] if interviewer and interviewer.get("id") else []
    who = application.get("full_name") or "the candidate"
    return ActionPlan(
        summary=f"Schedule a {round_name} interview for {who} on {start.strftime('%Y-%m-%d %H:%M')}. Confirm to create the round. PeoplePulse will not conduct the interview.",
        method="POST",
        path="/api/v1/interviews",
        body={
            "application_id": str(application["id"]),
            "round_name": round_name,
            "scheduled_start": start.isoformat(),
            "scheduled_end": end.isoformat(),
            "interviewer_ids": interviewer_ids,
        },
        permission="interview.schedule",
    )


def wants_regularization(message: str) -> bool:
    text = (message or "").lower()
    return any(phrase in text for phrase in ("regularization", "forgot to check", "missed punch", "missed check", "correct attendance"))


def leave_plan(message: str, types: Any, today: date | None = None) -> ActionPlan | None:
    if not wants_leave_write(message):
        return None
    start, end = parse_iso_dates(message, today)
    type_id = _first_type_id(types)
    if not start or not end or not type_id:
        return None
    reason = "Requested through the AI workspace"
    return ActionPlan(
        summary=f"Submit leave from {start.isoformat()} to {end.isoformat()}. The leave service will validate balance and open the manager approval workflow.",
        method="POST",
        path="/api/v1/leave/requests",
        body={"leave_type_id": type_id, "start_date": start.isoformat(), "end_date": end.isoformat(), "reason": reason},
        permission="leave.request",
    )


def regularization_plan(message: str, today: date | None = None) -> ActionPlan | None:
    if not wants_regularization(message):
        return None
    start, _end = parse_iso_dates(message, today)
    if start is None:
        return None
    noon = datetime.combine(start, datetime.min.time()).replace(hour=9, minute=30)
    evening = noon.replace(hour=18, minute=30)
    return ActionPlan(
        summary=f"Submit an attendance regularization for {start.isoformat()}. A manager must approve before the attendance record changes.",
        method="POST",
        path="/api/v1/attendance/regularizations",
        body={
            "work_date": start.isoformat(),
            "requested_check_in": noon.isoformat(),
            "requested_check_out": evening.isoformat(),
            "reason": "Requested through the AI workspace",
        },
        permission="attendance.checkin",
    )

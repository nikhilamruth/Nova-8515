from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")
UTC = timezone.utc


def utc_now() -> datetime:
    return datetime.now(UTC)


def to_ist(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(IST)


def ist_today() -> date:
    return datetime.now(IST).date()


def format_ist(dt: datetime | None, fmt: str = "%d %b %Y, %I:%M %p IST") -> str:
    converted = to_ist(dt)
    if converted is None:
        return ""
    return converted.strftime(fmt)

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def local_date(moment: datetime, tz: str) -> date:
    return moment.astimezone(ZoneInfo(tz)).date()


def day_key(moment: datetime, tz: str) -> str:
    return local_date(moment, tz).isoformat()


def month_key(moment: datetime, tz: str) -> str:
    return local_date(moment, tz).strftime("%Y-%m")


def start_of_local_day(day: date, tz: str) -> datetime:
    return datetime.combine(day, time.min, tzinfo=ZoneInfo(tz)).astimezone(timezone.utc)


def local_day_range(first: date, last: date, tz: str) -> tuple[datetime, datetime]:
    """UTC instants spanning [first 00:00, last+1 00:00) in the given zone."""
    return start_of_local_day(first, tz), start_of_local_day(last + timedelta(days=1), tz)

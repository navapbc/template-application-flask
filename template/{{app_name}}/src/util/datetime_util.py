from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo


def utcnow() -> datetime:
    """Current time in UTC tagged with timezone info marking it as UTC, unlike datetime.utcnow().

    See https://docs.python.org/3/library/datetime.html#datetime.datetime.utcnow
    """
    return datetime.now(timezone.utc)


def adjust_timezone(timestamp: datetime, timezone_str: str) -> datetime:
    """
    Utility method for converting a datetime object
    between different timezones. The string passed in
    can be any IANA timezone name, see zoneinfo.available_timezones()
    for all of them, but a few that are likely useful include:
    * UTC
    * America/New_York (US Eastern)
    * America/Chicago (US Central)
    * America/Denver (US Mountain)
    * America/Los_Angeles (US Pacific)

    The timezone data comes from the tzdata package when the system doesn't
    have it, which also keeps older names like US/Eastern working.
    """
    return timestamp.astimezone(ZoneInfo(timezone_str))


def datetime_str_to_date(datetime_str: str | None) -> date | None:
    if not datetime_str:
        return None
    return datetime.fromisoformat(datetime_str).date()

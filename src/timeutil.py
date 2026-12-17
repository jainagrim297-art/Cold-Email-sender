from datetime import datetime, timedelta, timezone


def local_day_range(offset_days: int = 0):
    """(start_utc_iso, end_utc_iso, local_midnight) for today+offset in the machine's local time."""
    d0 = datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=offset_days)
    return d0.astimezone(timezone.utc).isoformat(), (d0 + timedelta(days=1)).astimezone(timezone.utc).isoformat(), d0

import os
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo


HOSPITAL_TIMEZONE = ZoneInfo(os.getenv("HOSPITAL_TIMEZONE", "Asia/Kolkata"))


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def hospital_day(utc_timestamp):
    return utc_timestamp.replace(tzinfo=timezone.utc).astimezone(HOSPITAL_TIMEZONE).date()


def day_bounds(day):
    def midnight(date):
        return datetime.combine(date, time.min, HOSPITAL_TIMEZONE).astimezone(timezone.utc).replace(tzinfo=None)

    return midnight(day), midnight(day + timedelta(days=1))


def today_start_utc():
    return day_bounds(hospital_day(utc_now()))[0]

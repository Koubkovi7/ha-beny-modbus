"""Local-time daily charging windows, independent of HA automations."""
from datetime import timedelta


def parse_windows(value):
    """Parse one HH:MM-HH:MM window per line; reject overlapping/empty ranges."""
    windows = []
    for line in value.replace(",", "\n").splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split("-")
        if len(parts) != 2:
            raise ValueError("Use HH:MM-HH:MM on each line")
        minutes = []
        for part in parts:
            fields = part.strip().split(":")
            if len(fields) != 2 or any(len(field) != 2 or not field.isdigit() for field in fields):
                raise ValueError("Use HH:MM-HH:MM on each line")
            hour, minute = map(int, fields)
            if hour > 23 or minute > 59:
                raise ValueError("Time outside the clock")
            minutes.append(hour * 60 + minute)
        start, end = minutes
        if start == end:
            raise ValueError("Window must have a duration")
        windows.append((start, end))
    ranges = []
    for start, end in windows:
        ranges.extend([(start, end)] if start < end else [(start, 1440), (0, end)])
    ranges.sort()
    if any(left[1] > right[0] for left, right in zip(ranges, ranges[1:])):
        raise ValueError("Charging windows overlap")
    return tuple(sorted(windows))


def window_state(windows, now):
    """Return whether active and the latest local window-boundary identity."""
    today = now.date()
    minute = now.hour * 60 + now.minute
    events = []
    for offset in (-1, 0, 1):
        day = today + timedelta(days=offset)
        for start, end in windows:
            start_day = day
            end_day = day + timedelta(days=int(end <= start))
            events.append((start_day, start, True))
            events.append((end_day, end, False))
    candidates = [(day, boundary, is_start) for day, boundary, is_start in events
                  if day < today or (day == today and boundary <= minute)]
    if not candidates:
        return False, None
    day, boundary, active = max(candidates)
    return active, (day.isoformat(), boundary, active)

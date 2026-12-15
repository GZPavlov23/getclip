def parse_timestamp(text: str) -> int:
    """Turn "90", "1:30" or "1:02:03" into seconds. Raises ValueError for anything else."""
    parts = text.strip().split(":")
    if not 1 <= len(parts) <= 3 or not all(p.isdigit() for p in parts):
        raise ValueError(f"Not a timestamp: {text!r}")

    numbers = [int(p) for p in parts]
    # Every part after the first is minutes or seconds, so must be under 60.
    if any(n >= 60 for n in numbers[1:]):
        raise ValueError(f"Not a timestamp: {text!r}")

    seconds = 0
    for n in numbers:
        seconds = seconds * 60 + n
    return seconds


def format_timestamp(seconds: int) -> str:
    """The reverse of parse_timestamp: 90 -> "1:30", 3723 -> "1:02:03"."""
    seconds = int(seconds)
    h, remainder = divmod(seconds, 3600)
    m, s = divmod(remainder, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"

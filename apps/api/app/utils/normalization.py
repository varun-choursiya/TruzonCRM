from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
import re


def normalize_phone(raw_phone: str | None) -> str | None:
    """Normalize phone numbers (strip spaces, leading 0 or +91) for duplicate checks."""
    if not raw_phone:
        return None
    digits = re.sub(r"\D", "", str(raw_phone))
    if not digits:
        return None
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    return digits


def is_valid_phone(raw_phone: str | None) -> bool:
    norm = normalize_phone(raw_phone)
    return bool(norm and 10 <= len(norm) <= 15)


def parse_kw(raw_kw: object) -> Decimal | None:
    """Parse solar capacity values like '3 kw', '5kw ', '10', or 25 into Decimal."""
    if raw_kw is None:
        return None
    text = str(raw_kw).strip().lower()
    if not text:
        return None
    match = re.search(r"(\d+(?:\.\d+)?)", text)
    if not match:
        return None
    try:
        val = Decimal(match.group(1))
        return val.quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        return None


def parse_chance_range(raw_chance: object) -> tuple[str | None, int | None, int | None]:
    """Preserve original chance text (e.g. '50-60') and parse normalized min/max bounds."""
    if raw_chance is None:
        return None, None, None
    text = str(raw_chance).strip()
    if not text:
        return None, None, None

    cleaned = text.replace("%", "").strip()
    range_match = re.match(r"^(\d{1,3})\s*[-–to]+\s*(\d{1,3})$", cleaned, re.IGNORECASE)
    if range_match:
        low = max(0, min(100, int(range_match.group(1))))
        high = max(0, min(100, int(range_match.group(2))))
        if low > high:
            low, high = high, low
        return text, low, high

    single_match = re.match(r"^(\d{1,3})(?:\.0+)?$", cleaned)
    if single_match:
        val = max(0, min(100, int(single_match.group(1))))
        return text, val, val

    return text, None, None


def parse_excel_date(raw_date: object) -> date | None:
    """Parse Excel serial dates (1900 epoch), datetime/date objects, or string dates."""
    if raw_date is None:
        return None
    if isinstance(raw_date, datetime):
        return raw_date.date()
    if isinstance(raw_date, date):
        return raw_date

    text = str(raw_date).strip()
    if not text:
        return None

    # Numeric Excel serial date (e.g., 46354 -> 2026-11-28)
    try:
        serial = float(text)
        if 1000 <= serial <= 100000:
            excel_epoch = date(1899, 12, 30)
            return excel_epoch + timedelta(days=int(serial))
    except ValueError:
        pass

    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d-%b-%Y", "%d-%b"):
        try:
            parsed = datetime.strptime(text, fmt)
            if fmt == "%d-%b":
                parsed = parsed.replace(year=date.today().year)
            return parsed.date()
        except ValueError:
            continue
    return None

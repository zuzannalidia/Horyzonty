"""Small deterministic parsers. Dates and headcounts never become budgets."""

import re
from datetime import date


def extract_budget(text: str) -> float | None:
    number = r"(\d{1,3}(?:[ \u00a0]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?)"
    patterns = [
        rf"(?<![\d.\-]){number}\s*(?:PLN|zł|zloty|złotych|zl)\b",
        rf"\b(?:budget|budżet|budzet|max|maksymalnie|up to)\s*[:=]?\s*{number}(?![\d.\-])",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            amount = float(re.sub(r"\s", "", match[1]).replace(",", "."))
            if 50 <= amount <= 1_000_000:
                return amount
    return None


def extract_duration(text: str) -> int | None:
    match = re.search(
        r"\b(\d+)\s*-?\s*(days?|dni(?:owy|owa)?|nights?|noce|noc|weeks?|tydzień|tygodnie|tygodni)\b",
        text,
        re.I,
    )
    if not match:
        return None
    n = int(match[1])
    unit = match[2].lower()
    if unit.startswith(("week", "ty")):
        n *= 7
    elif unit.startswith(("night", "noc")):
        n += 1
    return n if 1 <= n <= 30 else None


def extract_date(text: str, today: date | None = None) -> str | None:
    today = today or date.today()
    iso = re.search(r"\b\d{4}-\d{2}-\d{2}\b", text)
    if iso:
        try:
            result = date.fromisoformat(iso[0])
            return result.isoformat() if result >= today else None
        except ValueError:
            return None
    month_groups = [
        "january jan stycznia styczeń",
        "february feb lutego luty",
        "march mar marca marzec",
        "april apr kwietnia kwiecień",
        "may maja maj",
        "june jun czerwca czerwiec",
        "july jul lipca lipiec",
        "august aug sierpnia sierpień",
        "september sep września wrzesień",
        "october oct października październik",
        "november nov listopada listopad",
        "december dec grudnia grudzień",
    ]
    for month, words in enumerate(month_groups, 1):
        alternatives = "|".join(words.split())
        match = re.search(rf"\b(\d{{1,2}})\s+(?:{alternatives})\b(?:\s+(\d{{4}}))?", text, re.I)
        if not match:
            match = re.search(
                rf"\b(?:{alternatives})\s+(\d{{1,2}})(?:,)?(?:\s+(\d{{4}}))?\b", text, re.I
            )
        if not match:
            continue
        years = [int(match[2])] if match[2] else range(today.year, today.year + 5)
        for year in years:
            try:
                result = date(year, month, int(match[1]))
                if result >= today:
                    return result.isoformat()
            except ValueError:
                continue
    return None

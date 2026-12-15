"""Deterministic Hindi / English / Hinglish date-time resolver.

The LLM only passes the patient's raw phrase ("kal nahi, Saturday subah"). This module turns it into a
concrete date and time window with plain rules, so the same input always gives the same output.
"""
import re
from dataclasses import dataclass, field
from datetime import date as Date, time, timedelta

NEGATIONS = {"nahi", "nahin", "nhi", "mat", "not", "no", "never", "cancel"}
CONTRASTS = {"but", "lekin", "par", "magar", "balki", "instead", "bajay"}
WEEKDAYS = {
    0: ["monday", "mon", "somvar", "somwar", "somvaar"],
    1: ["tuesday", "tue", "tues", "mangalvar", "mangalwar", "mangal"],
    2: ["wednesday", "wed", "budhvar", "budhwar", "budh"],
    3: ["thursday", "thu", "thur", "thurs", "guruvar", "guruwar", "veervar", "brihaspativar"],
    4: ["friday", "fri", "shukravar", "shukrawar", "shukra"],
    5: ["saturday", "sat", "shanivar", "shaniwar", "shani"],
    6: ["sunday", "sun", "ravivar", "raviwar", "itwar", "itvar"],
}
WEEKDAY_LOOKUP = {w: i for i, ws in WEEKDAYS.items() for w in ws}
MONTHS = {m: i + 1 for i, ms in enumerate([
    ["jan", "january", "janvari"], ["feb", "february", "farvari"], ["mar", "march"], ["apr", "april"],
    ["may"], ["jun", "june"], ["jul", "july"], ["aug", "august"], ["sep", "sept", "september"],
    ["oct", "october"], ["nov", "november"], ["dec", "december"],
]) for m in ms}
PARTS = {  # word -> (part_of_day, window start hour, window end hour)
    "subah": ("morning", 6, 12), "morning": ("morning", 6, 12), "savere": ("morning", 6, 12),
    "dopahar": ("afternoon", 12, 16), "afternoon": ("afternoon", 12, 16), "dophar": ("afternoon", 12, 16),
    "shaam": ("evening", 16, 21), "sham": ("evening", 16, 21), "evening": ("evening", 16, 21),
    "raat": ("evening", 18, 21), "night": ("evening", 18, 21),
}


@dataclass
class Resolved:
    date: Date | None = None
    part_of_day: str = "any"
    window_start: time | None = None
    window_end: time | None = None
    exact_time: time | None = None
    notes: list = field(default_factory=list)

    @property
    def has_date(self):
        return self.date is not None


def _tokens(text):
    return re.findall(r"[a-z]+|\d+(?::\d+)?(?:am|pm)?|[/\-.,;]", text.lower())


def _candidates(text, today):
    """Return list of (position, date, label) found in the phrase, in reading order."""
    t = text.lower()
    out = []
    for m in re.finditer(r"\b(aaj|today)\b", t):
        out.append((m.start(), today, "today"))
    for m in re.finditer(r"\b(parso|parson|day after tomorrow)\b", t):
        out.append((m.start(), today + timedelta(days=2), "day_after"))
    for m in re.finditer(r"\b(kal|tomorrow|tmrw|tom)\b", t):
        out.append((m.start(), today + timedelta(days=1), "tomorrow"))
    for m in re.finditer(r"\b(next|agle|agla|aglay)?\s*([a-z]+)\b", t):
        word = m.group(2)
        if word in WEEKDAY_LOOKUP and len(word) >= 3:
            wd = WEEKDAY_LOOKUP[word]
            delta = (wd - today.weekday()) % 7
            if delta == 0 or m.group(1):
                delta = delta or 7
            out.append((m.start(2), today + timedelta(days=delta), f"weekday:{word}"))
    for m in re.finditer(r"\b(\d{1,2})[/\-.](\d{1,2})(?:[/\-.](\d{2,4}))?\b", t):
        d, mo = int(m.group(1)), int(m.group(2))
        y = int(m.group(3)) if m.group(3) else today.year
        y += 2000 if y < 100 else 0
        try:
            dt = Date(y, mo, d)
            if not m.group(3) and dt < today:
                dt = Date(y + 1, mo, d)
            out.append((m.start(), dt, "numeric"))
        except ValueError:
            pass
    for m in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?([a-z]{3,9})\b", t):
        if m.group(2) in MONTHS:
            try:
                dt = Date(today.year, MONTHS[m.group(2)], int(m.group(1)))
                if dt < today:
                    dt = Date(today.year + 1, dt.month, dt.day)
                out.append((m.start(), dt, "day_month"))
            except ValueError:
                pass
    for m in re.finditer(r"\b([a-z]{3,9})\s+(\d{1,2})(?:st|nd|rd|th)?\b", t):
        if m.group(1) in MONTHS:
            try:
                dt = Date(today.year, MONTHS[m.group(1)], int(m.group(2)))
                if dt < today:
                    dt = Date(today.year + 1, dt.month, dt.day)
                out.append((m.start(), dt, "month_day"))
            except ValueError:
                pass
    return sorted(out, key=lambda x: x[0])


def _is_negated(text, pos, label_len=8):
    """True if a negation word follows the date word closely ("kal nahi")."""
    after = re.findall(r"[a-z]+", text.lower()[pos + 1: pos + 1 + label_len + 14])
    after = after[1:3]  # the two words after the date word itself
    return any(w in NEGATIONS for w in after)


def _time_of_day(text):
    t = text.lower()
    exact = None
    m = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", t)
    if m:
        h, mi = int(m.group(1)), int(m.group(2) or 0)
        if m.group(3) == "pm" and h < 12:
            h += 12
        if m.group(3) == "am" and h == 12:
            h = 0
        if h < 24 and mi < 60:
            exact = time(h, mi)
    if not exact:
        m = re.search(r"\b(\d{1,2}):(\d{2})\b", t)
        if m and int(m.group(1)) < 24 and int(m.group(2)) < 60:
            exact = time(int(m.group(1)), int(m.group(2)))
    part = None
    for w, (p, a, b) in PARTS.items():
        if re.search(rf"\b{w}\b", t):
            part = (p, a, b)
            break
    if not exact:
        m = re.search(r"\b(\d{1,2})\s*(?:baje|bje|o'?clock)\b", t)
        if m:
            h = int(m.group(1))
            if part and part[0] in ("afternoon", "evening") and h < 12:
                h += 12
            elif not part and 1 <= h <= 7:
                h += 12  # a clinic is not open at 3 AM; "3 baje" means afternoon
            if h < 24:
                exact = time(h, 0)
    return exact, part


def resolve(phrase, today, time_phrase=""):
    """phrase e.g. "kal nahi, Saturday subah". today = clinic-local date."""
    text = f"{phrase or ''} {time_phrase or ''}".strip()
    res = Resolved()
    if not text:
        return res
    # Only look at the part after the last contrast word ("... lekin Saturday") when present.
    words = re.findall(r"[a-z]+", text.lower())
    cands = _candidates(text, today)
    kept = [(p, d, lab) for p, d, lab in cands if not _is_negated(text, p)]
    if len(kept) != len(cands):
        res.notes.append("ignored negated date")
    if kept:
        res.date = kept[-1][1]  # the patient's final choice wins
    elif cands:
        res.notes.append("only negated dates found")
    exact, part = _time_of_day(text)
    if exact:
        res.exact_time = exact
    if part:
        res.part_of_day = part[0]
        res.window_start, res.window_end = time(part[1]), time(part[2])
    if CONTRASTS & set(words) and not kept:
        res.notes.append("contrast word without a date")
    return res

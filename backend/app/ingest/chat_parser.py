import re
from datetime import datetime

from app.ingest.text import Message, ParsedDocument

# WhatsApp Android: "12/31/23, 9:15 PM - Alice: hi"
_WA_ANDROID = re.compile(
    r"^(?P<date>\d{1,2}/\d{1,2}/\d{2,4}),?\s+(?P<time>\d{1,2}:\d{2}(?::\d{2})?\s*(?:[AaPp]\.?[Mm]\.?)?)"
    r"\s+-\s+(?P<speaker>[^:]{1,60}):\s?(?P<text>.*)$"
)
# WhatsApp iOS: "[12/31/23, 9:15:01 PM] Alice: hi"
_WA_IOS = re.compile(
    r"^\[(?P<date>\d{1,2}/\d{1,2}/\d{2,4}),?\s+(?P<time>[^\]]+)\]\s+"
    r"(?P<speaker>[^:]{1,60}):\s?(?P<text>.*)$"
)
# Generic: "Alice: hi" or "[10:02] Alice: hi"
_GENERIC = re.compile(
    r"^(?:\[[^\]]{1,30}\]\s*)?(?P<speaker>[A-Za-z][\w .'\-]{0,39}):\s+(?P<text>\S.*)$"
)

_DATE_FORMATS = [
    "%m/%d/%y %I:%M %p",
    "%m/%d/%y %I:%M:%S %p",
    "%m/%d/%Y %I:%M %p",
    "%m/%d/%Y %I:%M:%S %p",
    "%m/%d/%y %H:%M",
    "%m/%d/%y %H:%M:%S",
    "%m/%d/%Y %H:%M",
    "%m/%d/%Y %H:%M:%S",
    "%d/%m/%y %H:%M",
    "%d/%m/%Y %H:%M",
]

_SYSTEM_TEXT = ("<Media omitted>", "This message was deleted", "Messages and calls are end-to-end")


def _parse_ts(date: str, time: str) -> datetime | None:
    time = re.sub(r"[\u202f\u00a0]", " ", time).replace(".", "").upper().strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(f"{date} {time}", fmt)
        except ValueError:
            continue
    return None


def _match(line: str):
    for pattern in (_WA_ANDROID, _WA_IOS):
        m = pattern.match(line)
        if m:
            return m.group("speaker").strip(), m.group("text"), _parse_ts(m["date"], m["time"])
    m = _GENERIC.match(line)
    if m and len(m.group("speaker").split()) <= 4:
        return m.group("speaker").strip(), m.group("text"), None
    return None


def parse_chat(text: str) -> ParsedDocument:
    messages: list[Message] = []
    for raw_line in text.replace("\r\n", "\n").split("\n"):
        line = raw_line.strip().lstrip("\u200e")
        if not line:
            continue
        hit = _match(line)
        if hit:
            speaker, body, ts = hit
            messages.append(Message(body.strip(), speaker=speaker, timestamp=ts))
        elif messages:
            messages[-1].text += "\n" + line  # continuation of a multi-line message

    messages = [m for m in messages if m.text and not m.text.startswith(_SYSTEM_TEXT)]
    return ParsedDocument("chat", messages)


def looks_like_chat(text: str) -> bool:
    """Heuristic: most non-empty lines look like 'Speaker: message' with 2+ distinct speakers."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if len(lines) < 2:
        return False
    hits = [_match(ln) for ln in lines]
    matched = [h for h in hits if h]
    speakers = {h[0] for h in matched}
    return len(speakers) >= 2 and len(matched) / len(lines) >= 0.5

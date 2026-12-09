import re

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_URL = re.compile(r"https?://\S+|www\.\S+")
_PHONE = re.compile(r"(?<!\w)(?:\+?\d[\d\s().-]{7,}\d)(?!\w)")
_CARD_OR_ID = re.compile(r"\b\d{9,19}\b")


def redact(text: str, names: list[str] | None = None) -> str:
    """Remove obvious personal data before text leaves the machine.

    Covers emails, URLs, phone/ID numbers and any names we already know (people, chat
    speakers). It is not full NER, so unknown names in free text can still slip through.
    """
    text = _EMAIL.sub("[EMAIL]", text)
    text = _URL.sub("[URL]", text)
    text = _CARD_OR_ID.sub("[NUMBER]", text)
    text = _PHONE.sub("[PHONE]", text)
    for name in sorted({n for n in (names or []) if n and n.strip()}, key=len, reverse=True):
        parts = [name.strip()] + [p for p in name.split() if len(p) > 2]
        for part in parts:
            text = re.sub(rf"\b{re.escape(part)}\b", "[PERSON]", text, flags=re.IGNORECASE)
    return text

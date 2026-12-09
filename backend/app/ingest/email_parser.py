import re
from email import policy
from email.parser import BytesParser
from email.utils import parseaddr, parsedate_to_datetime
from html import unescape

from app.ingest.text import Message, ParsedDocument, normalize

# Lines that start quoted replies or signatures; everything after is not the sender's words.
_REPLY_MARKERS = [
    re.compile(r"^On .+ wrote:\s*$", re.IGNORECASE),
    re.compile(r"^-{2,}\s*Original Message\s*-{2,}", re.IGNORECASE),
    re.compile(r"^From: .+", re.IGNORECASE),
    re.compile(r"^-- ?$"),
    re.compile(r"^Sent from my ", re.IGNORECASE),
]


def _html_to_text(html: str) -> str:
    html = re.sub(r"(?is)<(script|style).*?</\1>", " ", html)
    html = re.sub(r"(?i)<br\s*/?>|</p>|</div>", "\n", html)
    return unescape(re.sub(r"<[^>]+>", " ", html))


def strip_quoted(body: str) -> str:
    kept = []
    for line in body.split("\n"):
        stripped = line.strip()
        if any(p.match(stripped) for p in _REPLY_MARKERS):
            break
        if stripped.startswith(">"):
            continue
        kept.append(line)
    return "\n".join(kept)


def parse_email(raw: bytes) -> ParsedDocument:
    msg = BytesParser(policy=policy.default).parsebytes(raw)

    body_part = msg.get_body(preferencelist=("plain", "html"))
    if body_part is None:
        body = ""
    else:
        body = body_part.get_content()
        if body_part.get_content_type() == "text/html":
            body = _html_to_text(body)

    sender_name, sender_addr = parseaddr(msg.get("From", ""))
    speaker = sender_name or sender_addr or None

    timestamp = None
    if msg.get("Date"):
        try:
            timestamp = parsedate_to_datetime(msg["Date"])
        except (TypeError, ValueError):
            timestamp = None

    text = normalize(strip_quoted(body))
    return ParsedDocument(
        "email",
        [Message(text, speaker=speaker, timestamp=timestamp)],
        metadata={"subject": msg.get("Subject", ""), "from": sender_addr},
    )

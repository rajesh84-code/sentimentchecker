import re
from dataclasses import dataclass, field
from datetime import datetime

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(])|\n{2,}")
_WS = re.compile(r"[ \t]+")


@dataclass
class Message:
    text: str
    speaker: str | None = None
    timestamp: datetime | None = None


@dataclass
class ParsedDocument:
    source_type: str  # text | email | chat | audio
    messages: list[Message]
    metadata: dict = field(default_factory=dict)

    @property
    def speakers(self) -> list[str]:
        seen: dict[str, None] = {}
        for m in self.messages:
            if m.speaker:
                seen.setdefault(m.speaker, None)
        return list(seen)

    def text_for(self, speaker: str | None = None) -> str:
        msgs = [m for m in self.messages if speaker is None or m.speaker == speaker]
        return "\n".join(m.text for m in msgs)

    def latest_timestamp(self, speaker: str | None = None) -> datetime | None:
        stamps = [
            m.timestamp
            for m in self.messages
            if m.timestamp and (speaker is None or m.speaker == speaker)
        ]
        return max(stamps) if stamps else None


def normalize(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [_WS.sub(" ", line).strip() for line in text.split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def split_sentences(text: str, max_chars: int = 400) -> list[str]:
    """Split text into sentence-sized chunks for scoring; long sentences are hard-wrapped."""
    chunks: list[str] = []
    for part in _SENTENCE_SPLIT.split(normalize(text)):
        part = part.replace("\n", " ").strip()
        if not part or not re.search(r"\w", part):
            continue
        while len(part) > max_chars:
            cut = part.rfind(" ", 0, max_chars)
            cut = cut if cut > 0 else max_chars
            chunks.append(part[:cut].strip())
            part = part[cut:].strip()
        if part:
            chunks.append(part)
    return chunks


def parse_plain_text(text: str) -> ParsedDocument:
    return ParsedDocument("text", [Message(normalize(text))])

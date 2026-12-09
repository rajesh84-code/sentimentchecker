from app.ingest.chat_parser import looks_like_chat, parse_chat
from app.ingest.email_parser import parse_email
from app.ingest.text import split_sentences

EMAIL = b"""From: Jane Doe <jane@example.com>
To: Bob <bob@example.com>
Subject: Project update
Date: Tue, 03 Dec 2024 10:15:00 -0500
Content-Type: text/plain; charset="utf-8"

Hi Bob,

I'm really worried we will miss the deadline again.

On Mon, Dec 2, 2024 at 9:00 AM Bob <bob@example.com> wrote:
> Everything is fine, relax!
"""

HTML_EMAIL = b"""From: sam@example.com
Subject: hi
Content-Type: text/html; charset="utf-8"

<html><body><p>Thanks so much, this is <b>great</b>!</p><style>p{}</style></body></html>
"""


def test_split_sentences_basic():
    assert split_sentences("Hello there. How are you? I'm fine!") == [
        "Hello there.",
        "How are you?",
        "I'm fine!",
    ]


def test_split_sentences_skips_empty_and_wraps_long():
    chunks = split_sentences("...\n\n" + "word " * 200, max_chars=100)
    assert all(len(c) <= 100 for c in chunks)
    assert len(chunks) >= 9


def test_parse_email_strips_quoted_reply():
    doc = parse_email(EMAIL)
    msg = doc.messages[0]
    assert doc.source_type == "email"
    assert msg.speaker == "Jane Doe"
    assert "worried" in msg.text
    assert "relax" not in msg.text and "wrote" not in msg.text
    assert msg.timestamp.year == 2024
    assert doc.metadata["subject"] == "Project update"


def test_parse_html_email():
    doc = parse_email(HTML_EMAIL)
    assert doc.messages[0].text == "Thanks so much, this is great !"
    assert doc.messages[0].speaker == "sam@example.com"


def test_parse_whatsapp_android_and_multiline():
    text = (
        "12/31/23, 9:15 PM - Alice: Happy new year!\n"
        "So excited\n"
        "12/31/23, 9:16 PM - Bob: <Media omitted>\n"
        "12/31/23, 9:17 PM - Bob: I miss you all\n"
    )
    doc = parse_chat(text)
    assert doc.speakers == ["Alice", "Bob"]
    assert doc.text_for("Alice") == "Happy new year!\nSo excited"
    assert doc.text_for("Bob") == "I miss you all"
    assert doc.latest_timestamp("Bob").minute == 17


def test_parse_whatsapp_ios():
    doc = parse_chat("[1/2/24, 10:01:05 AM] Carol: Morning\n[1/2/24, 10:02:00 AM] Dan: Hey")
    assert doc.speakers == ["Carol", "Dan"]
    assert doc.messages[0].timestamp.hour == 10


def test_parse_generic_chat():
    doc = parse_chat("Alice: hi\nBob: hello\n[10:02] Alice: how are you")
    assert doc.text_for("Alice") == "hi\nhow are you"


def test_looks_like_chat():
    assert looks_like_chat("Alice: hi\nBob: hello")
    assert not looks_like_chat("Note: this is a memo.\nIt has normal prose lines.\nAnd more.")
    assert not looks_like_chat("Just one line")

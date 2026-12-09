from tests.test_ingest import EMAIL


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["audio_enabled"] is True
    assert r.json()["llm_enabled"] is False


def test_analyze_plain_text_requires_person(client):
    r = client.post("/api/analyze/text", json={"text": "I am so happy today!"})
    assert r.status_code == 422
    assert "person" in r.json()["detail"].lower()


def test_analyze_plain_text(client):
    r = client.post("/api/analyze/text", json={"text": "I am so happy today!", "person": "Me"})
    assert r.status_code == 200, r.text
    a = r.json()["analyses"][0]
    assert a["mood"] == "joy"
    assert a["person_name"] == "Me"
    assert a["result"]["explanation"]["source"] == "template"


def test_analyze_chat_all_speakers(client):
    chat = "Alice: I'm thrilled with the launch!\nBob: Honestly I'm furious about the bugs."
    r = client.post("/api/analyze/text", json={"text": chat})
    body = r.json()
    assert r.status_code == 200
    assert body["speakers"] == ["Alice", "Bob"]
    moods = {a["person_name"]: a["mood"] for a in body["analyses"]}
    assert moods == {"Alice": "joy", "Bob": "anger"}


def test_analyze_chat_single_speaker_with_alias(client):
    chat = "Alice: I'm thrilled!\nBob: I'm furious."
    r = client.post("/api/analyze/text", json={"text": chat, "speaker": "Bob", "person": "Robert"})
    analyses = r.json()["analyses"]
    assert [a["person_name"] for a in analyses] == ["Robert"]
    assert analyses[0]["mood"] == "anger"


def test_analyze_chat_unknown_speaker(client):
    r = client.post("/api/analyze/text", json={"text": "A: hi\nB: yo", "speaker": "Zed"})
    assert r.status_code == 422


def test_upload_email_uses_sender_and_date(client):
    r = client.post("/api/analyze/file", files={"file": ("m.eml", EMAIL, "message/rfc822")})
    assert r.status_code == 200, r.text
    a = r.json()["analyses"][0]
    assert a["person_name"] == "Jane Doe"
    assert a["source_type"] == "email"
    assert a["mood"] == "fear"
    assert a["occurred_at"].startswith("2024-12-03T15:15")


def test_upload_audio(client):
    r = client.post(
        "/api/analyze/file",
        files={"file": ("a.wav", b"RIFF....", "audio/wav")},
        data={"person": "Caller"},
    )
    assert r.status_code == 200, r.text
    a = r.json()["analyses"][0]
    assert a["source_type"] == "audio"
    assert a["mood"] == "anger"
    assert a["result"]["voice_emotions"]["anger"] > 0.5
    assert a["result"]["voice_agrees"] is True
    assert a["result"]["transcript"]["segments"]


def test_upload_unsupported_type(client):
    r = client.post(
        "/api/analyze/file",
        files={"file": ("x.pdf", b"%PDF", "application/pdf")},
        data={"person": "X"},
    )
    assert r.status_code == 422


def test_audio_disabled():
    from fastapi.testclient import TestClient

    from app.explain.explainer import Explainer
    from app.main import create_app
    from tests.conftest import make_engine

    app = create_app(engine=make_engine(audio=False), explainer=Explainer(None))
    with TestClient(app) as c:
        r = c.post(
            "/api/analyze/file", files={"file": ("a.mp3", b"x", "audio/mpeg")}, data={"person": "P"}
        )
    assert r.status_code == 422
    assert "not enabled" in r.json()["detail"]


def test_people_and_timeline(client):
    for text in ["I am happy!", "I feel so sad and lonely.", "Nothing much."]:
        client.post("/api/analyze/text", json={"text": text, "person": "Sam"})
    people = client.get("/api/people").json()
    sam = next(p for p in people if p["name"] == "Sam")
    assert sam["analysis_count"] == 3

    tl = client.get(f"/api/people/{sam['id']}/timeline").json()
    assert [p["mood"] for p in tl["points"]] == ["joy", "sadness", "neutral"]

    detail = client.get(f"/api/analyses/{tl['points'][0]['id']}").json()
    assert detail["result"]["highlights"]

    assert client.delete(f"/api/people/{sam['id']}").status_code == 204
    assert client.get(f"/api/people/{sam['id']}/timeline").status_code == 404


def test_llm_explanation_is_redacted(llm_client):
    r = llm_client.post(
        "/api/analyze/text",
        json={"text": "Alice: I'm furious, email me at alice@corp.com\nBob: ok"},
    )
    assert r.status_code == 200
    alice = next(a for a in r.json()["analyses"] if a["person_name"] == "Alice")
    assert alice["result"]["explanation"] == {"source": "llm", "text": "Comes across as upset."}
    sent = "\n".join(llm_client.llm.calls)
    assert "alice@corp.com" not in sent and "Alice" not in sent


def test_llm_can_be_skipped_per_request(llm_client):
    r = llm_client.post(
        "/api/analyze/text", json={"text": "I'm happy", "person": "P", "use_llm": False}
    )
    assert r.json()["analyses"][0]["result"]["explanation"]["source"] == "template"
    assert llm_client.llm.calls == []

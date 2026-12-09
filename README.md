# Mood Predictor

Estimates a person's mood from the **tone** of their emails, chats and recorded
conversations, and tracks it over time.

> Mood estimates come from AI models and can be wrong. This is not a psychological or
> medical assessment. Only analyze messages you have permission to use.

## How it works

```
Input ──► Parse ──► Split into sentences ──► Emotion + sentiment models (per sentence)
  │                                                │
  └─ audio ─► Whisper transcript ──────────────────┤
           └► Voice-tone model (wav2vec2) ─────────┤
                                                   ▼
                                     Weighted fusion ─► mood + confidence
                                                   ▼
                     Explanation (template, or optional LLM on redacted text)
                                                   ▼
                                     SQLite ─► per-person timeline
```

| Step | Model (runs locally) |
| --- | --- |
| Text emotion (7 classes) | `j-hartmann/emotion-english-distilroberta-base` |
| Sentiment (neg/neu/pos) | `cardiffnlp/twitter-roberta-base-sentiment-latest` |
| Speech to text | `faster-whisper` (`small`) |
| Voice tone (4 classes) | `superb/wav2vec2-base-superb-er` |

- **Emails** (`.eml` or pasted with headers): sender becomes the person, the `Date` header
  places it on the timeline, and quoted replies and signatures are removed.
- **Chats** (WhatsApp exports, or `Name: message` lines): each speaker is analyzed
  separately. Pick one speaker with the *Chat speaker* field.
- **Audio** (`.wav .mp3 .m4a .ogg .flac .webm`): the transcript goes through the text
  models, and voice tone is blended in (`MOOD_VOICE_WEIGHT`, default 0.35). The whole
  recording is attributed to one person, because speakers are not separated yet.
- **LLM explanations** are off by default. When enabled, emails, phone numbers, URLs,
  long numbers and known names are replaced with placeholders before anything is sent.

## Run locally

Requirements: [uv](https://docs.astral.sh/uv/) and Node 20+. No system ffmpeg is needed.

```bash
# Backend (http://localhost:8000, docs at /docs)
cd backend
uv sync --all-extras
uv run uvicorn app.main:app --reload

# Frontend (http://localhost:5173, proxies /api to :8000)
cd frontend
npm install
npm run dev
```

The first analysis downloads the models (about 1.5 GB) to `~/.cache/huggingface`, so it
takes a while. Later runs take a few seconds.

To enable AI explanations, copy `.env.example` to `backend/.env` and set
`MOOD_LLM_PROVIDER` and the matching keys.

### Docker

```bash
docker compose up --build   # UI at http://localhost:8080
```

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Audio/LLM availability and model names |
| POST | `/api/analyze/text` | JSON `{text, person?, speaker?, source_type, use_llm}` |
| POST | `/api/analyze/file` | Multipart `file`, `person?`, `speaker?`, `use_llm` |
| GET | `/api/people` | People with analysis counts and latest mood |
| GET | `/api/people/{id}/timeline` | Mood points over time |
| DELETE | `/api/people/{id}` | Delete a person and all their analyses |
| GET | `/api/analyses/{id}` | Full analysis result |

## Tests

```bash
cd backend && uv run pytest            # fast tests, fake models
cd backend && uv run pytest -m slow    # loads the real models
cd backend && uv run ruff check .
cd frontend && npm test && npm run lint && npm run build
```

## Limitations and ideas

- English only. Swap the models in `.env` for multilingual ones if needed.
- Voice tone only covers neutral, happy, angry and sad.
- Ideas: speaker diarization for calls, Gmail/Slack connectors, login, and alerts on
  sustained negative mood.

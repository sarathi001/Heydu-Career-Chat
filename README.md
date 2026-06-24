# CareerCompass

A career-guidance chatbot for students. User questions go through a free,
NLP-based optimization pipeline (spaCy) before being sent to the Claude API.
The optimizer extracts entities and intent, injects student-profile context,
applies sensible defaults (India + previous Indian financial year) when the
user doesn't specify them, and embeds strong anti-hallucination guardrails
in the system prompt.

## Architecture

```
Student -> React UI -> FastAPI -> [NLP enrichment -> Defaults -> Prompt composer] -> Claude API
```

- **Frontend**: React + TypeScript + Vite
- **Backend**: FastAPI + spaCy (`en_core_web_sm`)
- **LLM**: Anthropic Claude
- **Profiles**: JSON file (swap for a real DB later)

## Quick start

### 1. Backend

```bash
cd backend
python3 -m venv venv
source venv/bin/activate           # Windows: venv\Scripts\activate
pip install -r requirements.txt
python -m spacy download en_core_web_sm
cp .env.example .env               # then edit .env and paste your API key
uvicorn app.main:app --reload
```

The API runs at http://localhost:8000. Health check: http://localhost:8000/health.

### 2. Frontend (in a separate terminal)

```bash
cd frontend
npm install
npm run dev
```

The UI runs at http://localhost:5173.

## Testing the API directly

```bash
curl -N -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"student_id":"stu_001","message":"how many candidates apply for a data engineer role"}'
```

You should see a `meta` SSE frame first (extracted entities, intent, applied
defaults), then the streaming answer.

## Adding students

Edit `backend/data/students.json` and add an entry. Update the `STUDENTS`
array in `frontend/src/App.tsx` to match. In production, both would come
from your auth system.

## Extending the optimizer

- **More entities**: add to `ENTITY_PATTERNS` in `app/services/nlp_enricher.py`.
- **More intents**: add to `INTENT_KEYWORDS` in the same file.
- **Stronger guardrails**: edit `SYSTEM_PROMPT` in `app/services/prompt_composer.py`.

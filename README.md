# Heydu Career Chat

A career-guidance chatbot for university students in India. Students ask
open-ended questions in natural language; the system optimizes the raw
question through a free, local NLP pipeline before sending it to the Claude
API, then streams the answer back with anti-hallucination guardrails, sticky
per-conversation defaults, and multi-turn persistence.

The core idea is that novice users don't know how to write good prompts.
Between the user and the LLM sits a **prompt-optimization layer** that
extracts entities, classifies intent, injects student-profile context,
applies sensible defaults (India + previous Indian financial year) when
the user omits them, and wraps everything in explicit anti-hallucination
rules. The LLM is then far more likely to produce a grounded, useful,
personalized answer.

## Architecture

```
+-----------+     +--------------------------------+     +-------------+
| React UI  | --> |          FastAPI                | --> | Claude API  |
| (Vite/TS) |     |                                 |     +-------------+
+-----------+     |  Enrich  ->  Compose  ->  Stream|
                  |    ^          ^                 |
                  |    |          |                 |
                  |  spaCy    Profile + Defaults    |
                  |  (local)  + Guardrails          |
                  |                                 |
                  |         SQLite (persistent)     |
                  +--------------------------------+
```

**Backend**: FastAPI + spaCy (`en_core_web_sm`) for local NLP, SQLite for
conversation persistence, Anthropic Python SDK for streaming Claude
responses.

**Frontend**: React 18 + TypeScript + Vite, with `react-markdown` +
`remark-gfm` for markdown/table rendering. Glassmorphism design with an
automatic light/dark theme.

**Storage**: single SQLite file — no database server needed. Conversations
persist indefinitely; a student can resume a chat from a month ago.

**LLM**: Anthropic Claude (default `claude-sonnet-4-6`) via streaming SSE.
Only the last N turns (default 10, configurable) are sent per request; full
history stays in SQLite and is loadable from the sidebar.

## Request lifecycle

Here's what happens when a student sends a message:

1. **Load profile** — read the student's profile from `data/students.json`
   (age, education, skills, target role, home location).
2. **Load or create conversation** — if the request carries a
   `conversation_id`, load it; otherwise create a new conversation and
   auto-title it from the first message.
3. **NLP enrich the new message** — spaCy tokenizes, normalizes
   abbreviations ("DE" → "data engineer", "certs" → "certifications"), and
   extracts entities (roles, skills, certs, locations, timeframes) via a
   custom `EntityRuler`. A keyword-based classifier assigns an intent
   (`career_statistics`, `salary_info`, `skill_roadmap`, etc.).
4. **Load recent history** — up to the last 10 turns (configurable) from
   SQLite.
5. **Resolve defaults with sticky logic** — if the message doesn't mention
   a location, walk the history newest-first looking for one. If nothing
   found, fall back to "India". Same logic for timeframe (falling back to
   previous Indian FY). This lets a student say "in Mumbai" once and have
   subsequent turns inherit that context.
6. **Compose the final prompt** — the system prompt carries the student's
   profile, the resolved defaults, and a long list of anti-hallucination
   rules (give ranges freely, don't fabricate precise numbers, lead with
   the answer, keep under 600 words, ask a follow-up if genuinely vague,
   surface assumptions naturally). Past turns are replayed as raw text in
   the messages array; only the current turn gets entity annotations.
7. **Log the prompt** — full record appended to `logs/prompts.jsonl` for
   later inspection.
8. **Persist the user message** — with extracted entities (used for future
   sticky-default lookups).
9. **Stream the response** — SSE from Claude, forwarded to the frontend.
   The first frame is `meta` (conversation ID, extracted entities, applied
   defaults). Text frames follow. On successful completion, the assistant
   response is persisted to SQLite.

## Repository structure

```
career-compass/
├── README.md                              # this file
├── .gitignore
├── bootstrap.py                           # one-shot project generator
│
├── backend/
│   ├── requirements.txt                   # Python dependencies
│   ├── .env.example                       # template for local secrets
│   │
│   ├── data/
│   │   ├── students.json                  # student profiles (swap for DB later)
│   │   └── careercompass.db               # SQLite conversations (auto-created, gitignored)
│   │
│   ├── logs/
│   │   └── prompts.jsonl                  # every optimized prompt (auto-created, gitignored)
│   │
│   └── app/
│       ├── __init__.py
│       ├── main.py                        # FastAPI entry point, CORS, router mounting
│       ├── config.py                      # settings loaded from .env
│       ├── dependencies.py                # cached singletons (spaCy, DB, Claude client)
│       │
│       ├── api/
│       │   ├── __init__.py
│       │   ├── chat.py                    # POST /api/chat — the main orchestrator
│       │   └── conversations.py           # GET /api/conversations, /messages
│       │
│       ├── services/
│       │   ├── __init__.py
│       │   ├── nlp_enricher.py            # spaCy pipeline + intent classifier
│       │   ├── profile_loader.py          # reads students.json (JSON now, DB later)
│       │   ├── defaults.py                # sticky defaults resolution
│       │   ├── prompt_composer.py         # builds system prompt + messages array
│       │   ├── conversation_store.py      # SQLite persistence for chats
│       │   ├── claude_client.py           # streaming Anthropic wrapper with retries
│       │   └── prompt_logger.py           # appends each prompt to JSONL
│       │
│       └── utils/
│           ├── __init__.py
│           └── financial_year.py          # Indian FY calculations (Apr–Mar)
│
└── frontend/
    ├── index.html
    ├── package.json                       # Node dependencies + scripts
    ├── tsconfig.json                      # TypeScript config
    ├── vite.config.ts                     # dev server + proxy to backend
    │
    └── src/
        ├── main.tsx                       # React root
        ├── App.tsx                        # top-level layout, sidebar + chat orchestration
        ├── styles.css                     # glassmorphism theme, light + dark
        ├── types.ts                       # TypeScript types shared across components
        │
        ├── hooks/
        │   └── useChat.ts                 # state + SSE stream reader + conversation loader
        │
        └── components/
            ├── Sidebar.tsx                # conversation list + new-chat button
            ├── StudentSelector.tsx        # dropdown to switch student (dev stand-in for auth)
            ├── Composer.tsx               # auto-resizing textarea + send button
            ├── MessageBubble.tsx          # renders one message (markdown, tables, images)
            └── MetaInfo.tsx               # blue chip showing intent, entities, defaults
```

## What each file does

### Backend

**`app/main.py`**
FastAPI application entry point. Configures logging, CORS, warms up
singletons on startup, mounts the `/api/chat` and `/api/conversations`
routers, exposes `/health`.

**`app/config.py`**
Typed settings loaded from `.env` via `pydantic-settings`. All keys are
prefixed with `CAREER_` (e.g. `CAREER_ANTHROPIC_API_KEY`). Controls the
Claude model, temperature, database path, spaCy model, history-turns
limit, and CORS origins.

**`app/dependencies.py`**
FastAPI dependency providers, each memoized with `lru_cache` so the
expensive singletons (spaCy model, SQLite connection factory, Claude
client) are created once at startup and injected into route handlers.
Also raises a clear 503 error if the Claude client is requested without
an API key configured.

**`app/api/chat.py`**
The main orchestrator. Handles `POST /api/chat`. Validates the student,
loads/creates the conversation, enriches the new message, loads recent
history, resolves sticky defaults, composes the prompt, logs it, persists
the user message, streams Claude's response, and persists the assistant
message on completion. Emits three SSE frame types: `meta`, `text`,
`error`, `done`.

**`app/api/conversations.py`**
Two read-only endpoints: `GET /api/conversations?student_id=...` returns
the list of chats for a student, most recent first. `GET
/api/conversations/{id}/messages?student_id=...` returns all messages in
one chat. Both enforce that a student can only see their own
conversations.

**`app/services/nlp_enricher.py`**
The free NLP optimization layer. Loads spaCy `en_core_web_sm` once,
registers an `EntityRuler` with domain-specific patterns (roles like
"data engineer", skills like "kafka", certifications like "aws certified
solutions architect", Indian cities, timeframes like "last year" and
"FY 2025"). Normalizes common student shorthand ("de", "swe", "certs")
before tokenization. Returns an `EnrichedQuery` dataclass with the
original text, normalized text, extracted entities, and the intent label
chosen by a keyword-scoring classifier.

**`app/services/profile_loader.py`**
Repository pattern for student profiles. Reads `data/students.json`,
validates each entry into a `StudentProfile` dataclass, caches the whole
map, exposes `get(student_id)` and `reload()`. The interface is
deliberately narrow so swapping in a real database later means changing
only this file.

**`app/services/defaults.py`**
The sticky-defaults resolver. Given the current `EnrichedQuery` and the
conversation history, decides which location and timeframe to inject
into the prompt. Priority: entities in the current question →
most-recent-mentioned entity anywhere in history → hard defaults (India,
previous Indian FY). Returns an `AppliedDefaults` with flags indicating
which path was taken (used in the meta frame so the UI can show
"inherited" vs. "default" chips).

**`app/services/prompt_composer.py`**
Builds the final `(system_prompt, messages_array)` pair sent to Claude.
The system prompt contains: the student profile, the resolved defaults,
and a long guardrails block with numbered anti-hallucination and style
rules (give ranges freely, don't fabricate precise numbers, lead with
the answer, keep answers brief, ask a follow-up when genuinely vague,
state assumptions naturally in prose, use markdown tables for
multi-dimensional comparisons). Past conversation turns are replayed as
raw text; only the current turn is annotated with extracted entities.
This module is the single place to iterate on prompt-engineering
quality.

**`app/services/conversation_store.py`**
SQLite-backed persistence. Two tables: `conversations` (id, student_id,
title, timestamps) and `messages` (id, conversation_id, role, content,
entities_json, timestamp). Auto-titles new conversations from the first
message. Enforces cascade deletes. All methods use a short-lived
connection per query for thread safety. The interface is a narrow set of
verbs (`create_conversation`, `add_message`, `get_messages`,
`list_conversations`, `touch_conversation`) so swapping this for a
Postgres implementation later means changing only this file.

**`app/services/claude_client.py`**
Wraps `anthropic.AsyncAnthropic` with a strongly-typed `ClaudeSettings`
dataclass, explicit API key passing (avoids the SDK's implicit env-var
lookup), configurable timeout, and bounded exponential retry on
`APITimeoutError` and `APIStatusError`. Exposes a single `stream(system,
messages)` async generator that yields text chunks.

**`app/services/prompt_logger.py`**
Appends one JSON record per request to `logs/prompts.jsonl`: timestamp,
student ID, conversation ID, original message, normalized message,
intent, entities, applied defaults, the full system prompt, and the
messages array sent to Claude. Wrapped in a broad `try/except` so a
logging failure never breaks the chat flow. This file is the primary
tool for iterating on prompt quality — when an answer disappoints, this
log tells you exactly what context Claude saw.

**`app/utils/financial_year.py`**
Pure-utility module for Indian financial year math. `FinancialYear`
dataclass with `label` ("FY 2025-26") and `date_range` ("April 2025 to
March 2026") properties. `current_fy(today)` returns the FY currently in
progress; `previous_fy(today)` returns the most recently completed FY,
used as the default timeframe when the student doesn't specify one.

**`data/students.json`**
Hand-authored student profiles. Each entry has `student_id`, `name`,
`age`, `education_level`, `field_of_study`, `institution`, `skills`,
`interests`, `target_role`, `location`, `years_of_experience`. The
optimizer reads these to personalize prompts. In production, this would
come from your auth system's user table.

**`data/careercompass.db`**
SQLite file, auto-created on first request. Contains all conversations
and messages. Gitignored. Delete this file to wipe all chat history.

**`logs/prompts.jsonl`**
Auto-created on first request. One JSON object per line, one line per
chat call. Gitignored. Useful commands: `tail -f logs/prompts.jsonl` to
watch live; `tail -n 1 logs/prompts.jsonl | python3 -m json.tool` to
pretty-print the latest.

### Frontend

**`index.html`**
Standard Vite entry point. Loads `/src/main.tsx`.

**`vite.config.ts`**
Dev-server config. Proxies `/api/*` to `http://127.0.0.1:8000` so the
frontend can call the backend without CORS in development. The
`127.0.0.1` (not `localhost`) is deliberate — Node prefers IPv6 for
`localhost` and uvicorn binds IPv4 by default, so `localhost` proxying
causes ECONNREFUSED.

**`tsconfig.json`**
Strict TypeScript with modern module resolution. No emit — Vite handles
the build.

**`src/main.tsx`**
Mounts the React app to `#root` with `StrictMode`. Loads `styles.css`.

**`src/App.tsx`**
Top-level layout. Owns the current student ID, the sidebar refresh
counter, and orchestrates the chat / sidebar / composer. Wires up
`onSend`, `onNewChat`, and `onSelect` handlers to the `useChat` hook.
Clears the chat when the student switches.

**`src/styles.css`**
The entire visual design. CSS variables at the top drive the color
scheme (three accent colors + glass tints). Uses `backdrop-filter` for
frosted-glass panels, a soft aurora-blob gradient background, gradient
text on the title, animated message appearance. A `prefers-color-scheme:
dark` block near the bottom auto-switches to a midnight-indigo palette.
Also styles markdown tables, images, code blocks, the sidebar, the
composer, and the error bar.

**`src/types.ts`**
Shared TypeScript types: `Role`, `Message`, `Conversation`,
`StoredMessage`, `MetaFrame`, `StudentOption`. Keeping them in one file
means renaming a field on the wire only requires editing one place on
the frontend.

**`src/hooks/useChat.ts`**
The chat state machine. Owns `messages`, `streaming`, `error`, and
`conversationId` state. Exposes `send()` (POST /api/chat, read the SSE
stream, update the assistant bubble incrementally), `loadConversation()`
(GET /api/conversations/{id}/messages, rehydrate the transcript),
`clearChat()` (reset state without touching the server), and
`clearError()`. Handles the three SSE frame types (`meta`, `text`,
`done`, `error`) and abort logic.

**`src/components/Sidebar.tsx`**
Left column: a large "＋ New chat" button and a scrollable list of past
conversations for the current student. Each list item shows the auto-
generated title and a relative date ("Today", "3 days ago", "Nov 12").
Fetches from `/api/conversations` on mount and whenever `refreshKey`
changes (bumped after every send so a new chat immediately appears at
the top).

**`src/components/StudentSelector.tsx`**
Dropdown in the header to switch between demo students. A stand-in for
real authentication — in production, the student ID would come from
your auth context.

**`src/components/Composer.tsx`**
Auto-resizing textarea + send button. Enter sends, Shift+Enter adds a
newline. Disabled during streaming.

**`src/components/MessageBubble.tsx`**
Renders one message. User bubbles are plain text on an indigo gradient.
Assistant bubbles run through `react-markdown` with `remark-gfm` for
tables, task lists, and strikethrough. A custom `img` renderer sizes
images, adds lazy loading, opens on click, and shows an inline error
chip if the URL fails. A custom `a` renderer opens links in new tabs.
For the last assistant message during streaming with no content yet,
shows an animated three-dot typing indicator.

**`src/components/MetaInfo.tsx`**
Small blue chip that renders above every assistant message. Shows the
detected intent, the extracted entities, the resolved location and
timeframe, and small tags marking whether each default was
system-injected, inherited from the conversation, or specified in the
current turn. This is deliberately visible so users understand what
inferences the system made.

## Setup

### Prerequisites

- Python 3.10+
- Node.js 20+
- An Anthropic API key

### Backend

```bash
cd backend
python3 -m venv venv
source venv/bin/activate            # Windows: venv\Scripts\activate
pip install -r requirements.txt
python -m spacy download en_core_web_sm
cp .env.example .env                # then edit .env, add CAREER_ANTHROPIC_API_KEY
uvicorn app.main:app --reload
```

The API runs at http://127.0.0.1:8000. Health check:
http://127.0.0.1:8000/health.

### Frontend

In a separate terminal:

```bash
cd frontend
npm install
npm run dev
```

The UI runs at http://localhost:5173.

## Configuration

All backend settings are read from `backend/.env` (prefixed with `CAREER_`)
and defined in `app/config.py`. Notable knobs:

| Setting | Default | What it does |
|---------|---------|--------------|
| `CAREER_ANTHROPIC_API_KEY` | (required) | Your Anthropic API key |
| `CAREER_CLAUDE_MODEL` | `claude-sonnet-4-6` | Which model to call |
| `CAREER_CLAUDE_MAX_TOKENS` | `1500` | Hard cap on response length (backstop for the 600-word soft rule in the prompt) |
| `CAREER_CLAUDE_TEMPERATURE` | `0.3` | Low temperature discourages embellishment; suited to factual answers |
| `CAREER_SPACY_MODEL` | `en_core_web_sm` | Which spaCy model to load |
| `CAREER_PROFILE_FILE` | `data/students.json` | Path to student profiles |
| `CAREER_DB_PATH` | `data/careercompass.db` | SQLite file location |
| `CAREER_HISTORY_TURNS_SENT_TO_CLAUDE` | `10` | Cap on prior turns included in each Claude call (full history still stored in SQLite) |
| `CAREER_LOG_LEVEL` | `INFO` | Standard Python logging levels |
| `CAREER_CORS_ORIGINS` | `["http://localhost:5173"]` | Allowed frontend origins |

## Testing without the frontend

```bash
# New conversation (omit conversation_id)
curl -N -X POST http://127.0.0.1:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"student_id":"stu_001","message":"typical salary for a data engineer in Mumbai"}'

# The response's meta frame will contain a conversation_id. Continue with it:
curl -N -X POST http://127.0.0.1:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"student_id":"stu_001","message":"what about certifications","conversation_id":"<paste-uuid>"}'
```

The second call should inherit "Mumbai" (sticky location).

## Iterating on prompt quality

The single most useful workflow when responses feel off is:

```bash
tail -f backend/logs/prompts.jsonl
```

Every request appends a full record — the original message, the normalized
form, the extracted entities, the applied defaults, and the exact system
prompt and messages array sent to Claude. When an answer disappoints, this
log tells you whether the failure was in enrichment (wrong entities),
defaults (wrong location/timeframe), composition (bad template), or the
model itself. After 10–20 such pairs you'll have a clear sense of which
specific phrasings need another pass.

To iterate on the prompt itself, edit `SYSTEM_PROMPT` in
`app/services/prompt_composer.py`. Restart uvicorn (or let `--reload` do
it) and ask the same question again to compare.

To extend entity coverage, add patterns to `ENTITY_PATTERNS` in
`app/services/nlp_enricher.py`. To add a new intent, add its keywords to
`INTENT_KEYWORDS` in the same file.

To add a new student profile, add an entry to `data/students.json` and
update the `STUDENTS` array in `frontend/src/App.tsx` to match.

## Data locations

- **Conversations** — `backend/data/careercompass.db` (SQLite). Delete to
  wipe all chat history.
- **Prompt logs** — `backend/logs/prompts.jsonl`. Rotate or truncate
  freely; not required for the app to function.
- **Student profiles** — `backend/data/students.json`. In production, this
  would be your users table.

## Where to swap for production

The current implementation makes these deliberate stand-ins that you'd
replace before going live:

- **Student profiles as JSON.** Replace `profile_loader.py`'s
  `_load_all()` with a query against your users table.
- **SQLite for conversations.** Replace `conversation_store.py`'s SQL
  with Postgres or your DB of choice. The class interface (5 methods)
  is designed to make this a one-file swap.
- **Student selector dropdown.** Replace the dropdown in `App.tsx` with
  your auth context — the student ID would come from a JWT or session.
- **No rate limiting.** Add per-student rate limits at the FastAPI layer
  before opening this up.
- **No PII scrubbing on inputs.** If students paste sensitive
  information (bank details, government IDs), it currently flows to
  Claude verbatim. Add a scrubber before enrichment.

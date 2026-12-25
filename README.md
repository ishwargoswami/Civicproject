# Theek Hua?

A full-stack civic proof-and-escalation platform connecting citizens, government officials, and administrators to report neighbourhood issues with photos, rally neighbour support, track transparent status timelines, and verify fixes with before/after proof.

## Live Links

- **Frontend (Vercel)**: https://theekhua.vercel.app
- **Backend API (Render)**: https://civic-platform-api-fgiy.onrender.com/api
- **Health Check**: https://civic-platform-api-fgiy.onrender.com/

## Features

- **Report without an account**: photo, map pin, and a tracking code to follow the report. Nearby open reports are shown first, to avoid duplicates.
- **Support**: one person, one voice. Supporters are told about every step.
- **Timeline**: every status change, who made it, and photos from citizens.
- **"Theek hua?" (Is it really fixed?)**: officials mark an issue as fixed; it closes only when the reporter confirms. A "no" reopens it.
- **Official complaint number**: link a report to the complaint filed with the city.
- **Notifications**: in the app, on the phone (also when the app is closed) and by email, for reporters and supporters.
- **Reports without internet**: saved on the phone with their photos and sent when the app is open and online again.
- **Moderation**: report and block, with a review queue for administrators.
- **Map, assistant and installable web app (PWA)**.

### Who can do what

| | Guest | Signed-in citizen | Verified official | Administrator |
|---|---|---|---|---|
| Report, browse, map, track, flag content | yes | yes | yes | yes |
| Support, comment | | yes | yes | yes |
| Confirm a fix | own report, same device | own or supported | own or supported | own or supported |
| Take on issues, change status | | | yes | yes |
| Close without confirmation, moderate | | | | yes |

## Tech Stack

- **Frontend**: React 18, TypeScript, Vite, Redux Toolkit, React Router 7, Tailwind CSS, Leaflet
- **Backend**: Django 5.0, DRF, SimpleJWT, PostgreSQL (prod) / SQLite (dev), Gunicorn, Brevo/Resend HTTP API for OTP emails

## Local Setup

### Prerequisites
- Node.js 20+
- Python 3.12+

### Frontend
```bash
npm install
cp .env.example .env
npm run dev
```
Runs at `http://localhost:5173`.

### Backend
```bash
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1   # Windows PowerShell (use `source venv/bin/activate` on macOS/Linux)
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py runserver
```
Runs at `http://localhost:8000/api/`.

To try the work pages of an official, a contractor and an administrator, run `python manage.py demo_accounts`. It adds
demo sign-ins and a few demo reports, and prints the sign-ins. It refuses to run against a live site.

## Key Environment Variables

- **Frontend (`.env` / Vercel)**: `VITE_API_BASE_URL`
- **Backend (`backend/.env` / Render)**:
  - `SECRET_KEY`, `DEBUG=False`, `DATABASE_URL`
  - `FRONTEND_URL` (your Vercel URL: emails link to it)
  - `REDIS_URL` (needed with more than one server process, so rate limits and caches are shared)
  - `CLIENT_IP_HEADER` (set for you on Render; elsewhere, a header your proxy always overwrites. Rate limits rely on it)
  - `CORS_ALLOWED_ORIGINS` (your exact Vercel URL, no trailing slash)
  - `BREVO_API_KEY` (or `RESEND_API_KEY`) + `DEFAULT_FROM_EMAIL` for OTP emails on Render Free tier (SMTP ports are blocked)

## Deployment

- **Backend**: Deploy `render.yaml` as a Render Blueprint (PostgreSQL + Gunicorn).
- **Frontend**: Deploy root via Vercel (`vercel.json` handles SPA routing and headers) with `VITE_API_BASE_URL` pointing to your Render `/api` URL.

## The Installed App

Each build lists its own files in the service worker (`scripts/prerender.js` fills in `public/service-worker.js`), so every
page opens without internet and phones notice each release. Reports themselves always come from the API.

**Reports written offline** wait in the phone's own storage (`src/utils/outbox.ts`) and are sent when the app is open and
has internet. Each carries a one-time key, so sending again after a lost answer never makes a second report
(`create_issue` in `backend/issues/services.py`). Comments, support and repair answers still need internet.

**Phone notifications** use Web Push and need no account or setup: the signing key comes from `SECRET_KEY`
(`backend/notifications/push.py`). People switch them on per phone. On an iPhone they work only after the app is added to
the home screen.

`public/icons/app-icon.svg` is the icon; the PNG copies exist because iPhones do not
accept SVG, so make them again when the SVG changes.

## Who Has an Issue

Each issue moves along a chain: ward representative, municipal or panchayat officer, contractor or city team, and
finally the citizen who checks the repair. Every turn records who had it, since when, its target date and how it ended.
Rules live in `backend/issues/workflow.py`; only `backend/issues/handovers.py` writes the record.

It also works before any office joins: the reporter can note which office they told (shown as their word, never counted
in anyone's track record) and can close the report once it is repaired.

**Partners join by asking.** `/join` explains it and holds the form. An administrator (an account with role `admin`) sees
the requests under Administration and approves or rejects them. Approving sets the role, office or organization, and
area; nothing else gives access. You can still change these by hand in the Django admin (`/admin/`).

**Late work is followed up.** When a target date passes, whoever has the issue is told. Two days later, whoever gave it to
them is told too. The free host has no scheduler, so visits trigger this check, at most every 15 minutes. With a
scheduler, run `python manage.py send_late_alerts` hourly and set `LATE_ALERT_EVERY_MINUTES=0`.

**Offices without an account can answer.** The reporter makes a private link (valid for 30 days) and sends it. Whoever has
it can say that work started, or that it is done with a photo. The answer is always marked as not from a verified
official, counts in nobody's track record, and the reporter still confirms the fix. See `backend/issues/reply_links.py`.

**Photos are taken live, at the place.** Reports and repairs offer the camera, never the gallery. Each photo is sent with
the phone's position, which must be within 200 m of the pin (plus what the phone is unsure of) and is not stored. See
`backend/issues/photo_spot.py`. Someone with a changed app can still fake this, so the reporter's check stays the real proof.

A reporter only suggests how urgent an issue is. It moves up a work queue once an official sets or confirms it.

## Useful Commands

```bash
npm run build       # Production build
npm run typecheck   # TypeScript check
npm run lint        # ESLint
npm test            # Frontend tests

cd backend
python manage.py test                       # Backend tests
python manage.py send_notification_emails   # Send queued phone notifications and emails; run every few minutes
python manage.py send_late_alerts           # Tell people about work past its target date
python manage.py drop_retired_tables        # List tables of removed features (--delete drops them)
```

## Civic AI Assistance

The platform includes a zero-cost, deterministic local Python AI suite (`backend/ai/`) engineered for human-in-the-loop civic reporting — **every suggestion requires explicit citizen confirmation**, and **no paid LLM keys are required**.

### Architecture

```mermaid
flowchart LR
  U["Citizen Draft (Text, Pin, Photo)"] --> API["POST /api/ai/suggest-report/"]
  API --> LANG["language.py (en/hi/gu/hinglish + Cleanup)"]
  API --> CLF["classifier.py (TF-IDF + LogReg + Rules Fallback)"]
  API --> SIM["similarity.py (500m Open Issues Cosine Top-3)"]
  API --> PQ["photo_quality.py (Laplacian Blur, Brightness, Res)"]
  API --> RT["routing.py (GMC/AMC Seeded Table)"]
  API --> LOG["AIDecisionLog (SHA-256 input_hash, accepted flag)"]
  CHAT["Assistant (/api/chatbot/message/send/)"] --> INT["intents.py (what is being asked)"] --> DB["Live issues, handover chain, records, routing"]
  FIN["Repair photo"] --> PM["photo_match.py (same picture as before?)"]
```

### How It Works

1. **Multilingual Classifier (`classifier.py`):** Word `(1, 2)` + character `char_wb (3, 5)` TF-IDF features with `LogisticRegression` trained deterministically from `backend/ai/data/ai_seed_examples.csv` (`256` synthetic examples across `road_pothole`, `garbage`, `water_drainage`, `streetlight` × `en`/`hi`/`gu`/`hinglish`). Fits in worker warmup (`wsgi.py` / `evaluate_ai --warmup-only`) and falls back gracefully to curated keyword scoring (`rules-fallback-v1.0`) if `scikit-learn` is unavailable.
2. **Language & Title Cleanup (`language.py`):** Script detection for Devanagari (`hi`) and Gujarati (`gu`), Hinglish token scoring, and conservative single-line title normalization without inventing facts.
3. **500m Duplicate Check (`similarity.py`):** Compares draft text via hybrid word/character TF-IDF cosine similarity against open issues (`OPEN_STATUSES`) within `500m` using Haversine coordinates, returning top 3 matches with similarity score, distance, and supporter count (`Support theirs`).
4. **Photo Quality & EXIF Strip (`photo_quality.py`):** Uses Pillow to compute Laplacian variance blur score, brightness, and resolution — returning **advisory warnings only** (never blocks valid uploads). All issue photo uploads strip EXIF/GPS camera metadata cleanly while keeping orientation.
5. **Department Routing (`routing.py`):** Deterministic municipal table for **Gandhinagar (GMC)** and **Ahmedabad (AMC)** with public source URLs and `checked_date`. Unknown cities return `null` honestly without fabricating officers or phone numbers.
6. **Assistant (`intents.py`, `assistant.py`, `assistant_texts.py`):** A small local model decides what is being asked, in English, Hindi, Gujarati or Hinglish. The answers are fixed sentences filled with live data: who has a report and for how long, problems near a place, an area summary, repair targets, departments. It remembers the last topic, asks when it is not sure, and shows the 112 emergency number when something sounds dangerous. It cannot invent facts, and it cannot hold a free conversation like a large language model.
   - Teach it: add a question to `backend/ai/data/chat_examples.csv`, then run `python manage.py test ai.test_assistant`.
   - Score on 85 questions it never saw (`chat_eval.csv`): the first guess is right for 67, and the right one is among the first three for 76. When it is not sure it offers those three as buttons. The questions were written by the developers, not collected from real users. Do not copy them into the examples.
   - In the admin, chat messages with the intent `unsure` show what people asked and it did not understand.
7. **Repair photo check (`photo_match.py`, `issues/repair_photos.py`):** Warns the people who check a repair when the photo is the same picture as in the report, or was used for another repair. It finds copies, not bad repairs, and it never blocks or closes anything.
8. **Voice typing (`VoiceInput.tsx`):** Uses the speech recognition built into the browser, in Gujarati, Hindi and English. Browsers without it show no microphone.

### Evaluation & Retraining

Run the reproducible benchmark (`data/ai_golden_eval.csv`, `128` held-out synthetic examples) to regenerate [`docs/ai-evaluation.md`](docs/ai-evaluation.md):

```bash
cd backend
python manage.py evaluate_ai
```

Current held-out benchmark (`tfidf-logreg-v1.0`): **121/128 (94.5%) accuracy** and **4/4 (100.0%)** duplicate top-3 precision on the synthetic retrieval benchmark (see [`docs/ai-evaluation.md`](docs/ai-evaluation.md)).

### Guardrails & Limitations

- Citizens confirm everything (`Accept` / `Dismiss`) — no auto-routing, auto-closure, or auto-escalation.
- `AIDecisionLog` hashes inputs via SHA-256 (`input_hash`) and stores zero raw PII text.
- No training on user submissions and no facial recognition.
- Synthetic seed/eval sets may score higher than noisy field slang; Gandhinagar/Ahmedabad routing does not cover other municipalities yet.

## License

MIT

# Civic Platform

A full-stack civic proof-and-escalation platform connecting citizens, government officials, and administrators to report neighbourhood issues with photos, rally neighbour support, track transparent status timelines, and verify fixes with before/after proof.

## Live Links

- **Frontend (Vercel)**: https://civic-platform-pink.vercel.app
- **Backend API (Render)**: https://civic-platform-api-fgiy.onrender.com/api
- **Health Check**: https://civic-platform-api-fgiy.onrender.com/

## Features

- **Issues**: Report with photos & location, vote, comment, and track status timelines.
- **Forum**: Discussions, polls, and petitions.
- **Events**: Browse, create, RSVP, and volunteer.
- **Maps**: Interactive Leaflet map with layers, clustering, and filters.
- **Transparency**: Public spending, projects, milestones, and performance charts.
- **Auth & Assistant**: Role-based JWT auth with email OTP verification, notifications, and live DB-grounded Civic Assistant.
- **PWA**: Installable web app with service worker and offline banner.

## Tech Stack

- **Frontend**: React 18, TypeScript, Vite, Redux Toolkit, React Router 7, Tailwind CSS, Leaflet, Recharts
- **Backend**: Django 5, DRF, SimpleJWT, PostgreSQL (prod) / SQLite (dev), Gunicorn, Brevo/Resend HTTP API for OTP emails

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

## Key Environment Variables

- **Frontend (`.env` / Vercel)**: `VITE_API_BASE_URL`
- **Backend (`backend/.env` / Render)**:
  - `SECRET_KEY`, `DEBUG=False`, `DATABASE_URL`
  - `CORS_ALLOWED_ORIGINS` (your exact Vercel URL, no trailing slash)
  - `BREVO_API_KEY` (or `RESEND_API_KEY`) + `DEFAULT_FROM_EMAIL` for OTP emails on Render Free tier (SMTP ports are blocked)

## Deployment

- **Backend**: Deploy `render.yaml` as a Render Blueprint (PostgreSQL + Gunicorn).
- **Frontend**: Deploy root via Vercel (`vercel.json` handles SPA routing and headers) with `VITE_API_BASE_URL` pointing to your Render `/api` URL.

## Useful Commands

```bash
npm run build       # Production build
npm run typecheck   # TypeScript check
npm run lint        # ESLint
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
  CHAT["Grounded Assistant (/api/chatbot/message/send/)"] --> DB["Live User Issues, SLA Constants, Routing"]
```

### How It Works

1. **Multilingual Classifier (`classifier.py`):** Word `(1, 2)` + character `char_wb (3, 5)` TF-IDF features with `LogisticRegression` trained deterministically from `backend/ai/data/ai_seed_examples.csv` (`256` synthetic examples across `road_pothole`, `garbage`, `water_drainage`, `streetlight` × `en`/`hi`/`gu`/`hinglish`). Fits in worker warmup (`wsgi.py` / `evaluate_ai --warmup-only`) and falls back gracefully to curated keyword scoring (`rules-fallback-v1.0`) if `scikit-learn` is unavailable.
2. **Language & Title Cleanup (`language.py`):** Script detection for Devanagari (`hi`) and Gujarati (`gu`), Hinglish token scoring, and conservative single-line title normalization without inventing facts.
3. **500m Duplicate Check (`similarity.py`):** Compares draft text via hybrid word/character TF-IDF cosine similarity against open issues (`OPEN_STATUSES`) within `500m` using Haversine coordinates, returning top 3 matches with similarity score, distance, and supporter count (`Support theirs`).
4. **Photo Quality & EXIF Strip (`photo_quality.py`):** Uses Pillow to compute Laplacian variance blur score, brightness, and resolution — returning **advisory warnings only** (never blocks valid uploads). All issue photo uploads strip EXIF/GPS camera metadata cleanly while keeping orientation.
5. **Department Routing (`routing.py`):** Deterministic municipal table for **Gandhinagar (GMC)** and **Ahmedabad (AMC)** with public source URLs and `checked_date`. Unknown cities return `null` honestly without fabricating officers or phone numbers.
6. **Grounded Assistant (`assistant.py`):** Queries live database records for the signed-in user (`my issues`), nearby open issues, `CANONICAL_CATEGORY_SPECS` SLA targets, and municipal routing across English/Hindi/Gujarati/Hinglish intents. External LLMs remain behind an optional off-by-default stub (`providers.py`, `AI_EXTERNAL_LLM_ENABLED=false`).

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

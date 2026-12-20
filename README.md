# Civic Platform

A full-stack civic tech platform connecting citizens, government officials, and administrators to report community issues, collaborate in forums, manage events, track public transparency data, and earn civic rewards.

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
- **Auth & Rewards**: Role-based JWT auth with email OTP verification, civic points/achievements, leaderboard, and AI assistant widget.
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

## License

MIT

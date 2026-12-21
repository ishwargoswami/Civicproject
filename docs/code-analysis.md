# Civic platform — code analysis (PR 1 foundation, 21 Dec 2026)

Repo: ishwargoswami/Civicproject @ dc6beec (main). Stack: React 18 + Vite 5 +
TypeScript + Redux Toolkit + Tailwind (frontend, Vercel); Django 5.0 + DRF +
PostgreSQL/SQLite (backend, Render-ready via render.yaml/build.sh).

## Baseline measured before changes
- `npm run typecheck`: **187 errors** (96 unused vars, rest type mismatches).
- `npm run lint`: **245 problems** (237 errors, 8 warnings).
- `npm run build`: passes; JS bundle 1,489 kB (gzip 399 kB) — single chunk,
  no code-splitting. Optimisation candidate for a later PR.
- Backend tests: **none existed**. Frontend tests: none.

## Root causes found (mapped to live QA)
1. **Silent write failures** — `src/services/api.ts` (1,169 lines) was a mock
   in-memory API for forum (posts/comments/votes/polls/petitions lived in a
   local array), while notifications/transparency in the same file were real
   HTTP. Issues/auth used `realApi.ts`. Forum backend endpoints existed all
   along; the frontend simply never called them. Notifications backend had
   models but **no views/urls** (every call 404'd). Issue creation used the
   real API but the form showed no error on rejection.
2. **Raw JSON errors** — auth slice literally did
   `JSON.stringify(error.response?.data)` into the UI. Backend error shapes
   are inconsistent ({message}/{detail}/{error}/DRF field errors).
3. **Duplicate signup after OTP** — OTP-send had no duplicate check;
   registration also never verified an OTP had been verified (frontend-only
   gate, bypassable via direct API call).
4. **Dummy stats** — hardcoded in Dashboard.tsx (8 issues/12 posts/6 events/
   4.8 impact, 2024 activity/highlights/events/updates), Hero (500+/10K+/
   25M+), Community (12,500+ members…), Impact (2,500+ communities, invented
   São Paulo/Kenya/Philippines case studies), Footer © 2025.
5. **AI chat blank/raw markdown** — sessionId persisted in localStorage but
   messages were never reloaded, so reopening showed an empty panel; replies
   rendered as plain text (literal `**`). Panel was fixed 420px wide
   (clipped on mobile). Points claims in code are consistent (10/report,
   20/event); QA inconsistency likely from seeded FAQ data in the DB.
6. **Images** — uploads stored on local disk (`backend/media/`), which is
   ephemeral on Render and not even served with DEBUG=False.
   django-storages/boto3 were in requirements but never configured.
   No client compression; phone photos upload at full size.
7. **Committed junk** — 94 `__pycache__/*.pyc`, `backend/db.sqlite3`
   (~1 MB dev DB with user data/hashes — treat as compromised, rotate),
   3 media JPGs. `.gitignore` already covered them; they were tracked anyway.
8. **Secrets hygiene** — no real secret literals in .py files. Risks:
   insecure fallback SECRET_KEY (also JWT signing key), OTP code in
   `OTPVerification.__str__` and printed to logs when email unconfigured,
   seeded test-user passwords in scripts/, weak password policy
   (min_length=6, validators not called), no OTP throttling/attempt limit,
   self-registration can claim role=official. (Values never echoed here.)
9. **Authorization holes** — reporter could PATCH own issue status/
   assigned_to (self-resolve); forum owner could PATCH is_pinned/is_locked.
10. **Transparency gaps** — `projects/over_budget/` required auth (401 for
    citizens), document `download/` endpoint missing, duplicate
    update_progress route.

## Dependencies
- Frontend unused (removed in PR 1): zod, react-hook-form,
  @tabler/icons-react (0 imports each). Added: vitest (dev, tests).
- Frontend old: vite 5, lucide-react 0.344, axios 1.6 — upgrade in a
  dedicated PR with visual check, not mixed into foundation.
- Backend pinned early-2024: Django 5.0.1 (EOL), DRF 3.14, Pillow 10.2,
  requests 2.31, gunicorn 21.2 — bump in a fast follow with tests green.
  Unused: celery/redis (no tasks), geopy (never imported),
  django-extensions (dev only). django-storages/boto3 now actually used.
  requirements-chatbot.txt is not installed by build.sh (chatbot AI deps
  absent in prod; FAQ fallback presumably active — verify).
- `npm audit` could not run in this environment (registry policy 403).

## Folder structure (current, kept in PR 1)
Frontend `src/{components,pages,router,services,store,types,utils,hooks,
styles}` and backend apps `{accounts,issues,forum,events,notifications,
transparency,maps,chatbot}` are reasonable. PR 1 only deletes the mock
service and adds utils/tests — no giant moves. Proposed later structure:
feature folders under src/features/{issues,forum,chat} once core loop lands;
services split per domain (already partly: eventsApi/mapsApi/settingsApi);
backend apps stay, with notifications producers wired to issue/forum events.

## What PR 1 changed (summary)
- Deleted mock `src/services/api.ts`; forum/notifications/transparency now
  call real Django endpoints via `realApi.ts` (ID normalisation, poll/
  petition refetch adapters). Notifications API implemented in Django.
- `src/utils/apiError.ts` mapper used across slices + OTP form; no raw JSON.
- OTP-send rejects duplicates before sending; register requires verified
  OTP and consumes it; OTP code removed from `__str__`.
- Dummy stats removed: dashboard derives from real Redux data with honest
  empty states; homepage numbers replaced with honest capability copy;
  invented case studies replaced with labelled example journeys; footer
  year dynamic.
- Chat: opens immediately, reloads history or starts fresh, welcome
  fallback, safe markdown rendering, mobile-safe width.
- Issue form: client-side image compression (WebP, max 1600px) and a
  visible error when saving fails.
- Storage: env-driven S3/R2 via django-storages, local fallback; SECRET_KEY
  fail-fast when DEBUG=False; .env.example synced for storage.
- Guards: citizens cannot self-resolve/self-assign via PATCH; forum
  pin/lock/featured read-only; transparency over_budget public + document
  download endpoint.
- Junk: db.sqlite3, media JPGs and __pycache__ removed from git tracking
  locally (see PR notes re connector deletion limits).
- Tests: backend 10 (auth OTP order, issue persistence, notifications);
  frontend 7 (error mapper, compression fallback) via vitest.

## Results after changes
- Backend tests: 10/10 pass. Frontend tests: 7/7 pass.
- Build: passes; JS 1,489 → 1,479 kB.
- Typecheck: 187 → 161 errors (remaining are pre-existing: 96 unused vars,
  type mismatches in events/maps/transparency pages — dedicated cleanup PR).
- Lint: 245 → 233 problems (mostly pre-existing explicit-any).

## Decisions needed from Ishwar
1. Confirm production backend URL + `VITE_API_BASE_URL` in Vercel and
   whether production DB is Postgres (DATABASE_URL) or SQLite on host.
2. Photo storage: create Cloudflare R2 (recommended, free egress) or S3
   bucket and set USE_S3 + keys in Render env; until then uploads remain
   on ephemeral disk.
3. Rotate anything that was in committed db.sqlite3; consider history
   rewrite later.
4. Backend dependency bump (Django 5.0 EOL) as next PR.

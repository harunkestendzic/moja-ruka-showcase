# Moja Ruka

Volunteering platform for Bosnia and Herzegovina. Organizations publish volunteer offers with a date, a time and how many people are needed; volunteers subscribe to topics and get notified. First scope: **volunteering only, Sarajevo only**. Workshops and educations are out of scope.

Owner: Harun (solo, learning, building a portfolio). Prefer simple, readable code over clever code. He must be able to understand and maintain everything.

## Stack
- Python 3.12, FastAPI, SQLAlchemy 2 (typed), Alembic, Pydantic v2 / pydantic-settings
- PostgreSQL: **Neon** in dev/prod, Docker Postgres locally for tests
- Server-side Jinja2 templates + small vanilla JS (no SPA, no JS framework). Mobile-first, PWA later.
- Auth: fastapi-users (email + password, Argon2id) + Google OAuth. Link accounts only by **verified** email.
- Email: Resend behind a `Notifier` interface (`ConsoleNotifier`, `EmailNotifier`, `TelegramNotifier`, `WebPushNotifier`; Viber later)
- Tooling: uv, pytest, ruff, pre-commit, Docker Compose, GitHub Actions. Hosting (not set up yet): Render (free) + Neon.

## Commands
- `uv sync` install deps
- `docker compose up -d db` local Postgres
- `uv run uvicorn app.main:app --reload` run app
- `uv run alembic revision --autogenerate -m "msg"` / `uv run alembic upgrade head`
- `uv run pytest -q` tests; `uv run ruff check . && uv run ruff format --check .` lint
- `./scripts/check.sh` = lint + tests (must pass before every commit to a milestone branch)

## Layout
```
app/main.py           app factory, routers
app/core/             config, security, db session, deps
app/models/           SQLAlchemy models
app/schemas/          Pydantic schemas
app/routers/          HTTP routes (thin)
app/services/         business logic + permission checks (all rules live here)
app/notifiers/        Notifier interface + implementations
app/templates/        Jinja2; app/static/ css, js, icons (tokens in static/css/tokens.css)
migrations/           Alembic
tests/                mirrors app/
docs/                 STATUS.md, DECISIONS.md, NEEDS_HUMAN.md, plans/
```

## Domain rules (do not break)
- Roles: volunteer, organization member (owner | editor), admin (superadmin). Everyone registers as a volunteer. Only the admin creates organizations and adds members (by the email of an existing verified account); volunteers ask through "Postani organizator". Members have their **own** accounts; there is no shared org login. Owners and editors both edit the organization's offers; only the owner (and the admin) edits the organization's profile (about us, contact, website, logo; owner 2026-11-26), identity fields stay admin-only. An organization made from a "Postani organizator" request gets the person who asked as its owner. Every change by an organizer or the admin goes into the audit log.
- Organizations: status `pending | verified | rejected`. Informal groups (`neformalna_grupa`) can be verified but never show the "Provjerena organizacija" badge. Only the admin changes an organization's identity (name, type, registration number, JIB).
- Offers: one to five topics (the first in menu order is the main one); no edits after an offer is over; status `pending | approved | rejected | expired`; `source_url`; `verified_at`; `expires_at`. There is no urgent flag: offers are sorted by start time. An offer is public only while its organization is `verified`; nobody approves offers one by one (the admin can take one down).
- Applications: "Javi se" takes a spot at once (no accept/decline by the organization for now); a time clash with another spot is a warning, never a block; withdrawing frees the spot.
- Subscriptions belong to the user (topics, city). City is Sarajevo only for now but keep it a column, not a constant.
- Accounts have no age limit. Store date of birth (the person can correct it; owner 2026-11-26). Under-18 rules (guardian consent) are paused until the legal answer (see docs/NEEDS_HUMAN.md); keep the stored data. Do not hard-block anyone.
- Every object access goes through a permission check in `app/services`. Never rely on the route alone. Write a test for each permission rule, including the negative case (someone else's object returns 403/404).
- Attendance (M10): after an offer starts, its organization's members mark each volunteer attended or no-show, with hours and an optional comment. Every user has a profile (`/volonteri/{id}`, experience and attendance record) that only the user, every member of a verified organization and the superadmin see, all of it (contact, comments, thanks, memberships; owner 2026-11-26: profiles are hidden only from other volunteers); other volunteers and the public get 404. Exception (owner 2026-11-28): the profiles of a verified organization's team (owners, editors) are open to anyone logged in, whole (their phone still only with "phone for volunteers"). Names everywhere link to it. No star ratings.

## Security rules
- No secrets in code, tests, logs, commits. Config from env via pydantic-settings. `.env` is never read, printed, or committed (hooks block it); `.env.example` documents keys.
- Passwords: Argon2id only. CSRF protection on all state-changing form routes. Secure, HttpOnly, SameSite cookies. Rate-limit login, register, password reset.
- Validate all input with Pydantic; use SQLAlchemy parameters only (no string SQL). Escape output (Jinja autoescape stays on).
- Personal data: collect the minimum. Log user ids, never emails or tokens.
- Never run destructive SQL against Neon production. Dev work uses the Neon `dev` branch / `DATABASE_URL`. Production URL is never in this environment.

## UI
- Language of all user-facing text: Bosnian (latin script). Code, comments, commits: English.
- **Read `DESIGN.md` before any UI work.** It is the design brief (bans, PWA rules, dark theme, the 30-point audit) and it runs as phases that each end with a stop for Harun's approval: for design work that wins over the autonomy protocol below. No application code for the redesign until Harun says "design approved, start implementing"; sketches and prototypes go in `/design`.
- Design tokens live only in `app/static/css/tokens.css` so the whole look can be swapped by editing one file.
- Restyle M16 (Harun, 2026-11-28) changes parts of the approved look: red top with the white logo, the wallpaper of topic icons, cards "Logo na granici" in layout B, radius 12/16 (see `docs/plans/m16.md`). Brand files come from `design/logotip` via `scripts/make_brand_assets.py`.
- Design approved (2026-11-26), direction "Crvena i žuta": decisions in `design/` (`direction.md`, `structure.md`, `screens.md`, `system.md`) and prototypes in `design/prototypes/`. New UI follows them; colours only from tokens (organization colours are the one documented exception in `app.css`). Words: "akcija" (never "ponuda") and "Moja mjesta" in the UI, gender-neutral wording, never names or initials of other volunteers.
- Minimum: text contrast 4.5:1, body text 16px (nothing under 13px), buttons at least 44px tall, color is never the only signal (states such as full, verified and errors always have text).

## How to work
- Work milestone by milestone from `ROADMAP.md`. Small commits, conventional messages (`feat:`, `fix:`, `test:`, `docs:`, `chore:`).
- Tests first for logic and permissions. A feature without a test is not done.
- Branch per milestone: `milestone/m<N>-<slug>`. Never push directly to `main`; merge via PR after checks and review pass (see `/milestone`).
- Keep `docs/STATUS.md` current (what is done, what is next) and log every non-trivial decision in `docs/DECISIONS.md` (date, decision, reason, alternative).
- Use the subagents: `reviewer` on every milestone diff, `security-auditor` on anything touching auth, permissions, sessions, uploads, or notifications, `test-writer` for coverage gaps.

## Autonomy protocol (Harun is usually NOT available)
Default: **decide and continue**. Pick the simplest reasonable option, log it in `docs/DECISIONS.md`, move on. Do not ask questions that have a sensible default.

Things that need credentials or accounts Harun has not provided (Resend key, Google OAuth client, Telegram bot token, VAPID keys, domain): build against the console/fake implementation, add a line to `docs/NEEDS_HUMAN.md`, and continue with other work. This is **not urgent**.

Create `docs/BLOCKED.md` (which makes the autopilot stop and notify him) **only** if all of these are true: you cannot make progress on any remaining milestone work, AND one of:
- a legal, financial, or irreversible decision is required (money, real user data, production deploy, deleting data);
- a secret may have leaked (committed key, logged token);
- the same failure persisted after three genuinely different fix attempts;
- the repo or environment is broken in a way you cannot repair safely.
In `BLOCKED.md` write: what happened, what you tried, what you need, and the single next action for Harun.

Never: force-push, rewrite published history, disable tests or hooks to get green, commit `.env`, deploy to production, spend money, or contact real users/organizations.

## Definition of done (per milestone)
1. Acceptance criteria in `ROADMAP.md` all met and demonstrable by tests.
2. `./scripts/check.sh` green on a fresh database (migrations from zero apply cleanly).
3. `reviewer` (and `security-auditor` where relevant) found no unresolved blocking issues.
4. `docs/STATUS.md` and `docs/DECISIONS.md` updated; PR merged; milestone ticked in `ROADMAP.md`.

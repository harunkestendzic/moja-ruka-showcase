<p align="center"><img src="logo.svg" alt="Moja Ruka" width="220"></p>

# Moja Ruka: a volunteering platform for Sarajevo

**Live at [mojaruka.ba](https://mojaruka.ba)** · built by [Harun Kestendžić](https://harunkestendzic.github.io/portfolio/projects/moja-ruka.html) · November to December 2026

Organizations in Sarajevo look for volunteers through Facebook groups, forwarded messages and posters, and people who would gladly help often hear about an action after it is over. Moja Ruka puts every action in one place: the day, the time, the place and how many more people are needed. Volunteers follow the topics they care about, get notified by push, email or Telegram, and take a spot with one tap ("Javi se").

The main repository is private. This showcase has the overview, screenshots and a few files from the real codebase.

| ![Home](screenshots/screen-home.jpg) | ![An action](screenshots/screen-akcija.jpg) | ![Moja mjesta](screenshots/screen-mjesta.jpg) | ![Ko dolazi](screenshots/screen-kodolazi.jpg) |
|---|---|---|---|
| What starts today | An action and "Javi se" | A volunteer's spots | Who is coming (organizer) |

Screenshots are from the app running locally with fictional demo data. The app's text is in Bosnian.

## Numbers

- **964** automated tests (pytest), every permission rule with its negative case
- **16** milestones shipped, each on its own branch and merged through a pull request
- **23** Alembic migrations, from zero on a fresh database in CI
- **3** notification channels: email (Resend), Telegram and Web Push

## What it does

- **Accounts:** email and password (Argon2id) or Google, email verification, password reset, rate limits and lockout.
- **Organizations:** owners and editors with their own accounts; an admin verifies each organization once, and only then do its actions go public.
- **Actions:** day, time, place, one to five topics and a number of spots. "Javi se" takes a spot at once; a time clash with another spot is a warning, never a block.
- **Notifications:** topic subscriptions; actions starting within 24 hours go out at once, the rest in a digest; nobody gets the same action twice on one channel.
- **Attendance and recognition:** organizers mark who came with hours; volunteers get milestones, thanks and a printable certificate.
- **Admin:** organizations, members, users and organizer requests, with an audit log of every change.
- **PWA:** installable, offline page, phone-first pages, OpenStreetMap map, "report a problem" with device details.
- **Hardening:** CSRF on every form, strict Content Security Policy, host check, request size limit, secure cookies, JSON logs without emails or tokens.

## Stack

Python 3.12 · FastAPI · SQLAlchemy 2 · Alembic · Pydantic v2 · PostgreSQL (Neon) · Jinja2 templates with a little vanilla JavaScript (no SPA) · fastapi-users · Resend · Telegram Bot API · Web Push · pytest · ruff · uv · Docker · GitHub Actions · Google Cloud Run · Cloudflare

## How it is built

```
Phone (browser or PWA)
  └─ HTTPS ─> FastAPI on Google Cloud Run
               middleware: CSRF, CSP, host check, size limit, rate limits
               routes (thin): read the form, render the page
               services: every rule and every permission check   <- the only place rules live
               SQLAlchemy ──> PostgreSQL (Neon)
               notifiers ──> email, Telegram, browser push
GitHub Actions (hourly) ── POST /jobs/run ──> digests, expiry, cleanup
```

Routes never decide permissions on their own. A non-member asking for an organization's object gets **404**, so they cannot tell it exists; a member whose role is too low gets an honest **403**.

## Files in this showcase

| File | What it shows |
|---|---|
| [`code/app/services/permissions.py`](code/app/services/permissions.py) | The permission helpers every service calls (404 for outsiders, 403 for a too-low role). |
| [`code/app/services/applications.py`](code/app/services/applications.py) | "Javi se": the row lock that stops two people taking the last spot, the time-clash warning, withdrawing. |
| [`code/app/notifiers/base.py`](code/app/notifiers/base.py) | The `Notifier` interface behind console, email, Telegram and push. |
| [`code/tests/test_offer_permissions.py`](code/tests/test_offer_permissions.py) | Who may create, edit and delete an organization's actions, including everyone who may not. |
| [`code/tests/test_application_apply.py`](code/tests/test_application_apply.py) | Tests for applying: full actions, one spot per person, time clashes, members of the organization, withdrawing someone else's spot. |
| [`docs/CLAUDE.md`](docs/CLAUDE.md) | The project rules file: domain rules, security rules, layout, definition of done. |
| [`docs/ROADMAP.md`](docs/ROADMAP.md) | The milestones from skeleton to launch. |

The code files are copies from the private repository at launch; they import modules that are not in this showcase, so they are for reading, not running.

## How I worked

I built Moja Ruka on my own with **Claude Code** as my coding agent. My part was the product and the guard rails: I wrote the rules file in `docs/CLAUDE.md`, planned the milestones, approved the design phase by phase, made the product decisions (who sees a volunteer's profile, no star ratings, no approving every action one by one) and tested sign-in, email, Telegram and push on real phones. Every milestone went past a separate reviewer agent, and anything touching sign-in, permissions, uploads or notifications past a security auditor agent; every non-trivial decision was logged with its reason and the alternative.

## The launch post

| ![1](launch/slide-1.jpg) | ![2](launch/slide-2.jpg) | ![3](launch/slide-3.jpg) | ![5](launch/slide-5.jpg) |
|---|---|---|---|

---

© 2026 Harun Kestendžić. Shown for portfolio purposes; all rights reserved.

# Roadmap

Note: M7 replaced the "urgent" flag and per-offer approval (offers follow their organization), see `docs/plans/m7.md`; older milestones below keep their original wording.

One milestone = one branch = one PR. The `/milestone` command takes the first unchecked milestone. Do them in order unless a dependency says otherwise.

- [x] M0 — Skeleton and tooling
  - FastAPI app factory, `/health`, pydantic-settings config, SQLAlchemy session, Alembic wired to `DATABASE_URL`
  - `docker-compose.yml` (Postgres for local/test), `pyproject.toml` (uv), ruff, pytest with a test database fixture
  - `scripts/check.sh`, pre-commit, GitHub Actions workflow running `check.sh`
  - Base Jinja layout with `tokens.css`, Bosnian `<html lang="bs">`
  - Done when: fresh clone → `uv sync && ./scripts/check.sh` passes; `/health` test exists; CI config present

- [x] M1 — Accounts and authentication
  - Models: users (incl. date_of_birth, guardian_consent), roles
  - Email + password (fastapi-users, Argon2id), email verification, password reset through `Notifier` (console implementation; Resend implementation behind config)
  - Google OAuth with linking by verified email only
  - Cookie sessions, CSRF, rate limiting on login/register/reset
  - Pages: register, login, logout, reset, profile (Bosnian copy)
  - Done when: tests cover register/login/verify/reset, wrong-password lockout/rate limit, Google link rules (with the provider mocked), under-18 consent flag; security-auditor clean

- [x] M2 — Organizations
  - Models: organizations, organization_members (owner|editor), invitations by email
  - Registration form (name, type: udruženje/fondacija/ustanova/neformalna grupa, registration number, JIB optional, city, website, contact email, description, proof upload or link)
  - Status: pending → verified | rejected; informal groups allowed with restrictions
  - Admin queue to review organizations (approve/reject with reason), "Provjerena organizacija" badge
  - Done when: permission tests (only owner invites; editor cannot change members; outsiders get 403/404); admin-only routes tested

- [x] M3 — Offers (CRUD + moderation)
  - Models: offers (title, description, topic, city, starts_at, duration, spots, urgent, source_url, verified_at, expires_at, status), topics table seeded
  - Create/edit/delete by org members only; status workflow; auto-approve for verified orgs, admin queue for others; urgent restrictions for unverified groups
  - Expiry job (offers past `expires_at` become `expired`)
  - Public list with filter by topic, search, pagination; detail page
  - Done when: every permission rule has positive and negative tests; migrations apply from zero

- [x] M4 — Volunteer experience
  - "Javi se" application (one per offer per user, org sees applicants, can mark accepted/declined)
  - Subscriptions (topics + city), manage in profile
  - Mobile-first pages per the design: offers list with urgent call on top, detail, notifications list, profile
  - Done when: end-to-end tests of apply flow; accessibility checks on key pages (contrast, labels, tap targets)

- [x] M5 — Notifications
  - `Notifier` interface + `notifications_log` (who, channel, offer, status, time; no personal data in logs)
  - Matching service: new approved offer → subscribers by topic/city; urgent offers notify immediately, others batch into a digest
  - Channels: Email (Resend adapter), Telegram bot linking (`/start <token>`), Web Push (VAPID, service worker); all behind config; fakes in tests
  - Unsubscribe link and per-channel preferences
  - Done when: matching and de-duplication tested (no double sends); channels without credentials degrade to console and are listed in `docs/NEEDS_HUMAN.md`

- [x] M6 — Hardening and deploy readiness
  - Security headers, CORS closed, request size limits, structured logging, error pages in Bosnian
  - Seed script with fictional organizations ("Primjer udruženja") and offers
  - `render.yaml`, production config notes, backup and restore notes for Neon, README with setup steps
  - Playwright (or httpx) smoke test of the critical path: register → org → offer → apply → notification
  - Full `security-auditor` pass over the whole codebase
  - Done when: smoke test green; audit findings of severity high are fixed or documented in `docs/DECISIONS.md`

- [x] M7 — Simplify offers, applications and accounts (owner feedback, see `docs/plans/m7.md`) — merged in #12

- [x] M8 — Superadmin manages organizations, organizer requests, audit log (see `docs/plans/m8.md`) — merged in #12

- [x] M9 — Frontend redesign (replaced by the design-first redesign, M15 and M16; merged in #12)
  - Design tokens, shell (header, mobile menu, bottom tab bar), landing page, offer and organization cards, restyled volunteer, organizer and admin pages
  - Done when: accessibility tests cover the new pages, CSP stays strict, pages checked at phone and desktop width

- [x] M10 — Experience and attendance (see `docs/plans/m10.md`)
  - Organizers mark attended / no-show with hours and an optional comment after an offer starts (30 days to change)
  - "Moje iskustvo": the volunteer's hours, actions, organizations, topics, charts and timeline
  - Organizers see the reliability of volunteers who applied to their offers; other volunteers never see it
  - Done when: permission tests for every rule including negative cases, accessible charts, reviewer and security-auditor clean

- [x] M11 — PWA (see `docs/plans/m11.md`)
  - Web app manifest, PNG icons (any, maskable, Apple), theme color, installable on Android, iOS and desktop
  - Service worker on every page: offline page, cached static files only (never pages with personal data)
  - Done when: tests for the manifest, icons, offline page and caching rules; CSP stays strict; checked installable in Chrome DevTools

- [x] M12 — Contacts and bug reports (owner's request 2026-11-25, see `docs/plans/m12.md`)
  - Optional phone number on every account; call / Viber / WhatsApp buttons on the applicants list and, for volunteers with a spot, on the offer (the organizer's contact)
  - "Prijavi problem" for everyone: stored, emailed to the admin, dashboard `/admin/problemi` with the device details, recent browser errors and the request id
  - Done when: tests for phone parsing, who sees which phone (and who does not), bug report saving, limits and admin-only access; security-auditor clean

- [x] Redesign (design-first, see `DESIGN.md` and `design/`): phases 0-6 approved by Harun; "design approved, start implementing" on 2026-11-26

- [x] M15 — Redesign implementation (see `docs/plans/m15.md`)
  - The eight screens of `design/screens.md` in the new look, the other pages with the least effort; words "akcija" / "Moja mjesta"; address, neighbourhood, what to bring, what we provide and certificate on actions with "Kako doći"; bulk attendance; back to the action after registration; profiles hidden only from other volunteers
  - Done when: accessibility and style tests pass for both themes, the 30-point audit of `DESIGN.md` is recorded, reviewer and security-auditor clean

- [x] M16 — Restyle (see `docs/plans/m16.md`): red top with the logo, the wallpaper of topic icons, cards "Logo na granici" in layout B, the other screens in the new look, motion (Harun, 2026-11-28)

- [x] M14 — Recognition (see `docs/plans/m14.md`): milestones, thanks by email, the city's week, year in review, printable certificate, gentle monthly counts; no points or rankings

- [ ] M13 — Images and public profiles (partly done in #12: logos and profile pictures with a crop step; public volunteer profiles were replaced by the owner's rule that profiles are hidden from other volunteers; cover images are not built)
  - Organization logo and cover image, volunteer avatar: type and size limits, re-encoded with Pillow, stored in the database
  - Public volunteer profiles (name, avatar, short bio, topics) with the privacy rules in `docs/DECISIONS.md`; under 18 never public
  - Richer organization profile
  - Done when: upload tests (wrong type, too large, huge pixel count, not an image), permission tests for who may change a picture, security-auditor clean

## Later (not now)
Star ratings (dropped by the owner), PDF certificate of volunteering, Viber channel, workshops/educations, more cities, partnerships (e.g. MUNJA / STAR.study).

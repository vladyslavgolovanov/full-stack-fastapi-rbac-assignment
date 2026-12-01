# RBAC take-home

Based on FastAPI Template commit `f8c6c147b12bb1c4d3253cc1b06f8b5ef81b10dd` and the [assignment README](https://github.com/evios/Fullstack-Dev-Test-Task/blob/10e85e03a1c6f6c1a14def2951d4893b4f6da512/README.md). Work is on `feat/role-based-access` in a new private repository retaining upstream history; the existing fork was left unchanged.

## Access model

| Capability | Admin | Manager | Member |
| --- | --- | --- | --- |
| Own profile, password and existing item features | Yes | Yes | Yes |
| List/read other users and metrics placeholder | Yes | Yes | No |
| Create/update/delete other users and change access | Yes | No | No |

Admin retains the template's access to all items; other roles retain their own items. Metrics is intentionally a protected placeholder. Registration always creates a Member. Registration and own-profile requests reject access fields. Authorization reads the current database user on every request, so existing tokens immediately obey role changes and deactivation. The UI refreshes identity every five seconds, guards direct navigation, and clears cached privileged content when access changes.

The migration maps existing superusers to Admin and everyone else to Member without changing active status, credentials, IDs, or items. Database constraints keep `role` and the legacy `is_superuser` flag consistent. Legacy admin updates remain compatible; sending `is_superuser=false` preserves a Manager and demotes an Admin to Member. Apply the migration and new application together; old writers that do not maintain the new constraint must not run concurrently.

## Safe local run

Use Docker Desktop (Linux VM). The standalone Compose file has a synthetic, disposable PostgreSQL database on tmpfs, an internal network, no Docker socket mount, and loopback-only published ports. Do not combine it with the upstream Compose files or use real credentials/data. Stopping the database discards its data.

```sh
export COMPOSE_PROJECT_NAME=evios-rbac-20261201
docker compose -f compose.local.yml build backend frontend browser
docker compose -f compose.local.yml up -d --wait db
docker compose -f compose.local.yml run --rm -T backend sh -c 'python -m app.test_database && alembic upgrade head && python -m app.demo_roles'
docker compose -f compose.local.yml up -d --wait backend frontend
```

Open http://127.0.0.1:15173 (API documentation: http://127.0.0.1:18080/docs). Synthetic demo accounts: `admin@example.com`, `manager@example.com`, `member@example.com`; each uses `Local-demo-2026!`. The seed command does not overwrite existing accounts.

Installation is confined to container builds: Bun uses its frozen lockfile and `--ignore-scripts`; Python uses the frozen lockfile and wheel-only installs except the hash-checked dkimpy 1.1.8 source build whose standard setuptools script was reviewed. Images are digest-pinned. No `curl | bash`, deployment scripts, or repository skills are executed. This is a focused execution precaution, not a guarantee that every dependency is vulnerability-free.

## Tests

Pytest deletes users and items. Run it only on this disposable stack. The fixture checks both the configured and actual database name against explicit `TEST_DATABASE_CONFIRM`, requiring an `_test` suffix before initialization or cleanup.

```sh
# Builds/migrates/verifies the synthetic target, then runs the full backend suite.
COMPOSE_PROJECT_NAME=evios-rbac-20261201 bash scripts/test.sh
# Reseed after pytest cleanup, then exercise the real browser.
docker compose -f compose.local.yml run --rm -T backend python -m app.demo_roles
docker compose -f compose.local.yml run --rm -T browser
# Run this on a fresh database name; it intentionally refuses reused databases.
docker compose -f compose.local.yml exec -T db createdb -U rbac rbac_migration_fresh_test
docker compose -f compose.local.yml run --rm -T -e DATABASE_URL=postgresql://rbac:local-synthetic-only@db:5432/rbac_migration_fresh_test -e TEST_DATABASE_CONFIRM=rbac_migration_fresh_test backend python tests/migration_check.py
```

The migration check populates the old schema with active/inactive superusers and regular users plus an item, verifies the upgrade and pre-existing tokens, then verifies downgrade preservation. Focused API and browser tests cover the access matrix, escalation attempts, live role/status changes, direct navigation, stale edit forms, deleted accounts, and privileged item cache removal. Password recovery tests mock only email transport so no external mail is sent.

For checks without network access:

```sh
docker run --rm --network none evios-rbac-20261201-backend sh -c 'ruff check --no-cache app tests && mypy --cache-dir /tmp/mypy app'
docker run --rm --network none evios-rbac-20261201-frontend bun run build
```

## Verification recorded on 2026-12-01

- Full backend suite: 69 passed (including 11 focused role cases).
- Chromium authorization suite: 8 passed, no retries.
- Populated migration upgrade, existing tokens, preserved rows/items, and downgrade: passed on a separate fresh database.
- Mismatched database confirmation: refused before database operations.
- Ruff, mypy (22 source files), changed frontend Biome checks, TypeScript and Vite production build: passed.
- Final diff and a delegated security/code review completed; identified stale-edit and cached-access issues were fixed and regression-tested.

Implementation and verification took approximately 30 minutes of elapsed time starting at 11:34:47 UTC, excluding the earlier security review. Backend warnings concern inherited Starlette/httpx deprecation and the absent bundled frontend in the separate-service development image. Other browsers and hosted CI were not run.

## Scope and submission status

Authentic raw AI exports are **pending** in `ai-conversations/`; the author will supply them before submission. No fabricated transcript is included. Review and mark confidentiality redactions before publishing. No upstream PR, organizer contact, or deployment was performed. GitHub Actions are disabled in this new repository; hosted CI is unverified.

Unrelated inherited behaviors were not expanded into this assignment: onboarding email includes the initial password, and password-reset links are reusable during their validity period. The disposable setup disables SMTP. The ordinary upstream Docker/deployment paths remain outside the approved local execution path.

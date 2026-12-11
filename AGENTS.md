# Repository Guidelines

## Project Structure & Module Organization

Commerce Reel Lab is currently a planning and prototype workspace. Root Markdown files contain requirements and feasibility analysis; standalone HTML files provide dashboards. Read `Development_Instructions_v2.md` and `Development_Plan_v2.md` before implementation, and keep dashboard summaries consistent with those documents.

The planned application layout is:

- `apps/web/`: React and TypeScript interface.
- `services/api/`: FastAPI, SQLAlchemy, and Alembic.
- `services/worker/`: queued media processing, FFmpeg, and provider adapters.
- `packages/contracts/`: JSON Schema and generated types.
- `infra/`: Compose configuration and environment examples.
- `tests/`: unit, integration, end-to-end tests, and fixtures.
- `docs/`: architecture decisions, runbooks, provider manifests, and QA reports.

These directories have not yet been scaffolded.

## Build, Test, and Development Commands

There is currently no package manifest, build pipeline, or executable test suite. Open the root `.html` files in a browser to inspect the dashboards.

The implementation plan specifies `docker compose up --build` for local startup after Compose configuration exists. Validate it and document the required working directory and environment setup in a README. Add exact build, lint, migration, and test commands when their tooling is introduced; do not describe planned commands as verified.

## Coding Style & Naming Conventions

Preserve the existing Markdown hierarchy and document version naming, such as `Development_Plan_v2.md`. Keep prose concise and distinguish proposed targets from measured results.

For new code, use four-space Python indentation, two-space TypeScript indentation, `snake_case` Python functions, and `PascalCase` React components. These are starting conventions; no formatter or linter is configured. Store timeline values as integer milliseconds and money as minor units or Decimal.

## Testing Guidelines

No testing framework or coverage threshold is configured. Establish reproducible tests alongside implementation, using PostgreSQL for database integration and mock adapters for external providers.

Follow acceptance cases T01–T13 in `Development_Instructions_v2.md`: prioritize timeline integrity, approval invalidation, budget limits, uncertain submissions, access control, and restore behavior. Record media-quality measurements and sanitized evidence; distinguish mocks from live validation.

## Commit & Pull Request Guidelines

This directory has no Git metadata, so historical commit conventions cannot be determined. Use concise, imperative commit subjects, such as `Add render job state contract`.

PRs should explain scope and behavior, link applicable requirements, report validation, and identify migrations, configuration changes, and limitations. Include screenshots for dashboard or interface changes.

## Security & Configuration

Keep credentials server-side and environment examples empty. Preserve original assets, record provenance and rights, and block exports containing unapproved claims or assets. Keep initial publishing manual and P1 features outside the P0 implementation scope.

## Stage Completion Deliverables

For each completed stage, add a sanitized record in `docs/stages/records/` and generate both the Markdown completion report and responsive standalone HTML dashboard with `python scripts/build_stage_reports.py`. Run its `--check` mode before finishing. Record blocked stages as blocked, historical results as historical, and keep release-gate status separate. Follow `docs/runbooks/STAGE_REPORTING.md`.

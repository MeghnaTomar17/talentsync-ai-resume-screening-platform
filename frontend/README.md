# TalentSync AI frontend

The `frontend/` directory contains the canonical TalentSync product interface: a React 19 and TypeScript single-page application built with Vite. Candidate, recruiter, authentication, analysis, and career-guidance workflows use the FastAPI backend. The old Streamlit UI is outside this package and is a legacy local demo.

Owner-reported deployment (2026-12-14): [TalentSync frontend](https://talentsync.meghnatomar.live), backed by [FastAPI health endpoint](https://api.talentsync.meghnatomar.live/health). Deployment details and availability limitations are documented in [`../docs/DEPLOYMENT.md`](../docs/DEPLOYMENT.md).

## Run locally

Use Node.js 22 LTS and npm. From this directory:

```powershell
npm ci
Copy-Item .env.example .env
npm run dev
```

Open the Vite URL, normally `http://localhost:5173`. Start the backend separately as described in [`../docs/LOCAL_SETUP.md`](../docs/LOCAL_SETUP.md). `VITE_API_BASE_URL` selects the API origin and defaults to `http://localhost:8000`; Vite variables are public in the browser bundle, so never put secrets in them.

## Checks

```powershell
npm run lint
npm test
npm run build
```

`npm test` runs Vitest and Testing Library unit tests. Optional Chromium journeys and the axe accessibility audit are in `e2e/`; they need Playwright (and `axe-core` for the audit), a running backend, and a disposable migrated test database because they create accounts and screening data. Read the script prerequisites and [`../docs/TESTING.md`](../docs/TESTING.md) before running them.

## Application structure

```text
src/
  api/          shared Axios client and endpoint helpers
  components/   shared UI and domain components
  hooks/        reusable React hooks
  layouts/      public and authenticated workspace shells
  pages/        landing, auth, candidate, and recruiter screens
  routes/       route definitions and access guards
  services/     feature-level API services
  store/        client state where needed
  styles/       global styles, tokens, and theme rules
  types/        shared TypeScript contracts
  utils/        formatting, validation, and UI helpers
  __tests__/    Vitest test setup and unit tests
public/         static files and brand assets
e2e/            optional browser journeys and synthetic PDF fixtures
```

TanStack Query manages server state, React Router handles navigation, and the app uses the project's existing CSS design system and components. Tailwind/shadcn are not configured dependencies in the current frontend; this guide describes the code that exists rather than a proposed stack.

See the [root README](../README.md) for product overview, architecture, and quick start, and the [documentation index](../docs/README.md) for API, setup, privacy, and operations references.

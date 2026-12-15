## Why this project exists

Forge is a personal workout logger that will be deployed on a public website. It has two repos:

- `forge-fastapi` (this repo): the FastAPI backend. It uses SQLModel and Alembic on Neon Postgres and verifies Neon Auth tokens.
- `forge-react` (sibling folder `../forge-react`): the React, TypeScript and Vite frontend that calls this API.

The owner is building Forge to learn system design, agentic programming, and how a greenfield project becomes a working application. Understanding every layer from the bottom up matters more than speed.

## How to work in this repo

- Work one step at a time. Before starting a step, state what it is, why it comes next, which files it touches, and how it will be verified. Wait for approval before changing anything.
- After each step, explain what changed and why. Name the concepts involved (for example dependency injection, migrations or JWKS), the alternatives you considered, and how the owner can verify the result themselves.
- Keep each diff small enough to read in one sitting. Do not bundle unrelated changes or do work that was not asked for.
- This repo owns the API contract. When a request or response shape changes, say what the frontend must change to match.

## Safety

- Never read or print `.env`. Use `.env.sample` for variable names. `DATABASE_URL` holds credentials.
- Never run a destructive database operation, including a downgrade, without explicit approval. Treat every migration as a step that needs approval first.

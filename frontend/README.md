# Frontend

This folder holds the user interface: React, TypeScript, and Vite. The root [README](../README.md) explains the whole project.

Set up the backend once: `cd backend && python3.14 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt`.

Commands, run in this folder:

- `npm install`: install the dependencies.
- `npm run dev`: start the development server. It sends `/api` requests to port 8000, so start the backend first: `cd ../backend && .venv/bin/uvicorn app.main:create_app --factory --port 8000`.
- `npm test`: run the tests.
- `npm run build`: check the types and write the static bundle to `dist/`.

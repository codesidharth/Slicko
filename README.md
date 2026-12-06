# SLICKO E-Commerce Platform

| Folder | What goes here |
|---|---|
| `backend/`  | Django + DRF code (all APIs and business logic) |
| `frontend/` | React web app (storefront and admin pages) |

## Getting started

**Backend** (run inside `backend/`)
1. Create and activate a virtual environment: `python -m venv .venv`, then `source .venv/bin/activate` (Windows: `.venv\Scripts\activate`)
2. Install packages: `pip install -r requirements.txt`
3. Copy `.env.example` to `.env` and fill in the values (ask the Team Lead for them)
4. Run migrations: `python manage.py migrate`
5. Start the server: `python manage.py runserver`

**Frontend** (run inside `frontend/`)
1. `npm install`
2. `npm run dev`

## Rules
1. Each person creates the app for their own module inside `backend/apps/`, using only the agreed names (accounts, catalog, cart, orders, management, notifications), and asks before creating any other.
2. Apart from creating your own app, do not add, rename or move folders. Put new code inside the existing folders and files.
3. The database schema is `backend/slicko_schema.sql`. Do not change it without Team Lead approval.
4. Always commit your app's `migrations/` folder. Never edit a migration after it has been applied.
5. Never commit `.env` or any file with passwords or keys. Only `.env.example` (with no values) goes to Git.
6. Work on a branch, open a pull request, never push directly to `main`.
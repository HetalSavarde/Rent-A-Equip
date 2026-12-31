# Rent-A-Equip

A full-stack sports equipment rental marketplace. List your gear and rent from others with one account.

**Live demo:** https://rent-a-equip-frontend.onrender.com/

## Features

- **List and rent:** post equipment with a daily rate and pickup location, browse and filter, send booking requests
- **Booking flow:** the lister accepts or rejects, then marks the gear returned
- **Fines:** late returns are charged `days overdue × daily rate × quantity`
- **Payment tracking:** money changes hands offline, and the lister marks rent and fines as paid
- **Reviews and damage reports** after a return
- **Admin app:** a separate dashboard for users, listings, rentals, fines and damage reports

## Tech stack

| Part | Built with |
|---|---|
| Backend | Python 3.12, FastAPI, SQLAlchemy 2 (async), Alembic, Pydantic, JWT |
| Database | PostgreSQL |
| Background jobs | Celery, Redis |
| Frontend and admin | React, TypeScript, Vite, Tailwind CSS |
| Local setup | Docker Compose |
| Hosting | Render (apps), Neon (database) |

## Background jobs and deployment

The project includes a **Celery worker with a Redis broker**, scheduled to check for overdue rentals every night at midnight IST. Docker Compose runs it locally.

**The live deployment does not run Celery or Redis**, because I didn't have suitable free hosting for them. To work without a worker, the API also updates overdue rentals and fines when a user loads their rentals or fines.

```
React app ─┐
           ├─▶ FastAPI ─▶ PostgreSQL
Admin app ─┘                  ▲
                              │
           Redis ─▶ Celery worker   (local only)
```

## Rental flow

```
pending ──▶ active ──▶ returned
   │           │           ▲
   │           └▶ overdue ─┘
   └──▶ rejected / cancelled
```

## Run it locally

You need Docker Desktop and Node.js 18+.

```bash
git clone https://github.com/HetalSavarde/Rent-A-Equip.git
cd Rent-A-Equip
cp .env.example .env
cp backend/.env.example backend/.env
```

Add this line to the `.env` in the main folder, so the containers can reach the database and Redis:

```
DATABASE_URL=postgresql+asyncpg://postgres:postgres@db:5432/rentaequip
CELERY_BROKER_URL=redis://redis:6379/0
CELERY_RESULT_BACKEND=redis://redis:6379/1
```

Start the backend and create the tables:

```bash
docker compose up -d --build
docker compose exec api alembic upgrade head
```

To run without the worker, as the live site does, use `docker compose up -d --build api`.

Start the frontend:

```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

For the admin app, do the same inside `admin/`. To create an admin, register an account and run:

```bash
docker compose exec db psql -U postgres -d rentaequip -c "UPDATE users SET role='admin' WHERE email='you@example.com';"
```

| Service | URL |
|---|---|
| Frontend | http://localhost:3000 |
| Admin | http://localhost:5173 |
| API docs | http://localhost:8000/docs |

## Project structure

```
backend/
  app/api/        routes
  app/services/   business logic
  app/models/     database tables
  app/schemas/    request and response shapes
  app/tasks/      Celery tasks
  alembic/        migrations
frontend/         user-facing React app
admin/            admin React app
docker-compose.yml
```

## Known limitations

- Some fields in the admin app show blank, and suspended users appear as active
- Notification tasks are placeholders that only print messages

# Weather Universe

A database-driven weather monitoring and alert system built with **Django** and **SQLite** (development) / **PostgreSQL & Supabase** (production). IM2 project, CSIT327-G1.

## Features

### Standard Features (PD1)
- **Account Registration**: Server-side validation (full name, unique case-insensitive email, strong matching password), PBKDF2 password hashing, default `USER` role.
- **Login / Logout**: Email-based authentication with clear success/error feedback and POST-only logout.
- **Role-Based Dashboards**: Separate `USER` and `ADMIN` dashboards with view-level `@role_required` protection (returns HTTP 403 on cross-role access).
- **User Profile**: View and edit own profile (`full_name`, `email`, `contact_number`, `profile_photo` up to 2 MB) bound strictly to `request.user`.

### Core Feature: Monitored Location Tracking & Weather Alert Rules (PD2 & PD3 Hardened)
- **Admin Management**: Manage supported locations (`SupportedLocation`) and record weather observations (`WeatherReading`) with automatic severe-weather flagging for Disaster Universe.
- **User Monitored Locations**: Add, edit, set a single default location (wrapped in `transaction.atomic()`), and remove monitored locations with confirmation dialogs.
- **User Alert Rules**: Configure per-location threshold rules (`TEMP`, `RAIN`, `WIND`) with server-side range checks, duplicate prevention, and active triggered warning banners.
- **Hardening (PD3)**: Server-side form & business-rule validation, database `CheckConstraint`/`UniqueConstraint` and `PROTECT`/`SET_NULL`/`CASCADE` foreign keys, N+1 query elimination via `select_related`/`prefetch_related`, custom `403`, `404`, and `500` error pages, CSRF & POST-only delete enforcement, and automated Django tests.

## Setup

```bash
python -m venv venv
venv\Scripts\activate          # Windows   (macOS/Linux: source venv/bin/activate)
pip install -r requirements.txt

copy .env.example .env         # macOS/Linux: cp .env.example .env
# Edit .env and set a strong SECRET_KEY (leave USE_POSTGRES=False for local SQLite,
# or set USE_POSTGRES=True with your PostgreSQL/Supabase credentials).
```

Run migrations and start the development server:

```bash
python manage.py migrate
python manage.py createsuperuser     # creates an ADMIN account (asks for email, full name, password)
python manage.py runserver
```

Open `http://127.0.0.1:8000/`. New sign-ups are always `USER`; administrators are created with `createsuperuser` or via Django Admin (`/admin/`).

## Running Automated Tests

Run the entire test suite (both `accounts` and `weather` apps):

```bash
python manage.py test
```

Run with verbose output to see every test case:

```bash
python manage.py test -v 2
```

Run only the core weather feature tests or account tests:

```bash
python manage.py test weather
python manage.py test accounts
```

> **Note:** With `USE_POSTGRES=False` in `.env`, tests run automatically against an in-memory SQLite database with zero extra setup. If `USE_POSTGRES=True`, ensure the configured PostgreSQL user has `CREATEDB` permission.

## Notes
- Secrets and `DEBUG` live in `.env`, which is git-ignored. Never commit `.env`.
- Project reports are stored in the `docs/` folder.

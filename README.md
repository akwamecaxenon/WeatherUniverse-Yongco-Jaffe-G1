# Weather Universe

A database-driven weather monitoring and severe-weather alert system built with **Django**, **WhiteNoise**, **Gunicorn**, and **PostgreSQL (Supabase)**, deployed on **Render**. CSIT327 – Information Management 2 (Section G1).

- **Live Deployment:** https://weatheruniverse-yongco-jaffe-g1.onrender.com
- **GitHub Repository:** https://github.com/akwamecaxenon/WeatherUniverse-Yongco-Jaffe-G1

## Test Accounts

The deployed database is automatically seeded with working accounts for each role (test passwords only):

| Role | Email | Password |
| :--- | :--- | :--- |
| Administrator (`ADMIN`) | `admin@weatheruniverse.test` | `AdminTest123!` |
| Registered User (`USER`) | `user@weatheruniverse.test` | `UserTest123!` |
| Registered User 2 (`USER`, cross-user isolation check) | `other@weatheruniverse.test` | `UserTest123!` |

## Features

### Standard Features (PD1)
- **Account Registration**: Server-side validation (full name, unique case-insensitive email, strong matching password), PBKDF2 password hashing, default `USER` role.
- **Login / Logout**: Email-based authentication with clear success/error feedback and POST-only logout.
- **Role-Based Dashboards**: Separate `USER` and `ADMIN` dashboards with view-level `@role_required` protection (returns HTTP 403 on cross-role access).
- **User Profile**: View and edit own profile (`full_name`, `email`, `contact_number`, `profile_photo` up to 2 MB) bound strictly to `request.user`.

### Core Feature: Monitored Location Tracking & Weather Alert Rules (PD2 & PD3 Hardened)
- **Admin Management**: Manage supported locations (`SupportedLocation`) and record weather observations (`WeatherReading`) with meteorological validation and automatic severe-weather flagging for Disaster Universe.
- **User Monitored Locations**: Add, edit, set a single default location (wrapped in `transaction.atomic()`), and remove monitored locations with confirmation dialogs and automatic default promotion.
- **User Alert Rules**: Configure per-location threshold rules (`TEMP`, `RAIN`, `WIND`) with server-side range checks, duplicate prevention, and active triggered warning banners.
- **Hardening (PD3)**: Database `CheckConstraint`/`UniqueConstraint` and `PROTECT`/`SET_NULL`/`CASCADE` foreign keys, N+1 query elimination via `select_related`/`prefetch_related`, custom `403`, `404`, and `500` error pages, CSRF & POST-only delete enforcement, and 61 automated Django tests.

## Deployment Steps (Render + Supabase)

1. **Provision Hosted PostgreSQL on Supabase**
   - Create a new free project on [Supabase](https://supabase.com) and set a strong database password.
   - Open **Connect → Connection String**, switch the method to **Session pooler** (IPv4-compatible with Render's free tier on port `5432`), and copy the PostgreSQL URI (`DATABASE_URL`).
2. **Configure Production Settings in Django**
   - Added `gunicorn`, `whitenoise`, and `dj-database-url` to `requirements.txt`.
   - Configured `WeatherUniverse/settings.py` with `WhiteNoiseMiddleware`, `STATIC_ROOT = BASE_DIR / "staticfiles"`, `CompressedStaticFilesStorage`, `DATABASE_URL` support (`ssl_require=True`), automatic `ALLOWED_HOSTS` / `CSRF_TRUSTED_ORIGINS` from `RENDER_EXTERNAL_HOSTNAME`, and HTTPS proxy security headers (`SECURE_PROXY_SSL_HEADER`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `SECURE_SSL_REDIRECT`).
   - Added `build.sh` (installs requirements, runs `collectstatic`, applies migrations, and runs idempotent `python manage.py seed_demo`), `render.yaml`, and `.python-version` (`3.12.8`).
3. **Deploy Web Service on Render**
   - Create a **New Web Service** on [Render](https://render.com) connected to the `main` branch of this GitHub repository.
   - Set **Build Command** to `./build.sh` and **Start Command** to `gunicorn WeatherUniverse.wsgi:application`.
   - Configure Environment Variables in Render (never committed to Git):
     - `DEBUG=False`
     - `SECRET_KEY=<random-production-secret>`
     - `DATABASE_URL=<supabase-session-pooler-uri>`
     - `PYTHON_VERSION=3.12.8`
   - Deploy and verify HTTPS access, static CSS loading, test account login, seeded Central Visayas weather data, HTTP 403 role protection, and custom HTTP 404 page (`/weather/nonexistent-page/`).

## Local Development Setup

```bash
python -m venv venv
venv\Scripts\activate          # Windows   (macOS/Linux: source venv/bin/activate)
pip install -r requirements.txt

copy .env.example .env         # macOS/Linux: cp .env.example .env
# Edit .env and set SECRET_KEY (leave DATABASE_URL blank and USE_POSTGRES=False for local SQLite)

python manage.py migrate
python manage.py seed_demo     # creates the standard test accounts and sample Cebu weather data
python manage.py runserver
```

Open `http://127.0.0.1:8000/`.

## Running Automated Tests

Run the full test suite (`accounts` + `weather`, 61 tests):

```bash
python manage.py test
```

Run with verbose output or per app:

```bash
python manage.py test -v 2
python manage.py test weather
python manage.py test accounts
```

## Documentation (`docs/`)
- `docs/WeatherUniverse-Yongco-Jaffe-G1-PD2.pdf` — Project Development 2 Implementation Report
- `docs/WeatherUniverse-Yongco-Jaffe-G1-PD3.pdf` — Project Development 3 Hardening Report
- `docs/WeatherUniverse-Yongco-Jaffe-G1-SRS.pdf` — Final Software Requirements Specification (SRS)

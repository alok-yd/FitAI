# FitAI

FitAI is an early-stage wellness application. This repository starts from an empty GitHub repository; it does not contain a pre-existing FitAI Foundation. The current implementation is a deliberately bounded working vertical slice, **not** the complete multi-platform product described in the original build brief and not a medical service.

## What works today

- Firebase Email/Password authentication with email verification, password reset and Firebase ID-token verification by the API when configured. Local legacy authentication remains available until Firebase mode is configured.
- Authenticated profile creation/editing, including optional goals, dietary preferences and allergy notes.
- Server-side USDA FoodData Central search and nutrient lookup.
- Decimal-based portion calculations and persistence of source-labelled meal nutrition snapshots.
- Authenticated daily meal log and nutrition totals.
- Responsive browser interface served by the API.
- PostgreSQL Docker Compose configuration, Alembic migration, OpenAPI docs and API-focused tests.

USDA data is queried live and not bundled as synthetic example content. Create a FoodData Central API key at <https://fdc.nal.usda.gov/api-key-signup.html> and set `FDC_API_KEY`; until then, food search and meal persistence respond with an explicit configuration error. Food values are estimates for recorded portions, and some USDA records lack the complete macro set required for logging.

## Firebase Authentication setup

The provided web-app configuration is public Firebase client configuration, not an Admin credential. Enable **Authentication → Sign-in method → Email/Password** in the Firebase Console and add `localhost` and `127.0.0.1` to authorized domains. Follow [Firebase setup](docs/FIREBASE_SETUP.md) for API key restrictions, Admin credentials, emulator use and the existing-account linking behavior.

Copy `.env.example` to `.env` to configure the supplied Firebase web app settings. The FastAPI backend also needs Google Application Default Credentials to verify revocation status. For local development, follow the setup guide; never put service-account JSON in the repository. Firebase configuration is returned to the browser from `/api/v1/config/firebase`; Admin credentials are never sent to it.

## Run locally with Docker

Requires Docker Engine and Docker Compose v2.

```sh
cp .env.example .env
# Set JWT_SECRET to a unique random value (32+ characters); optionally set FDC_API_KEY.
# Configure Google ADC for Firebase Admin token verification; see docs/FIREBASE_SETUP.md.
docker compose up --build
```

Open <http://localhost:8000>. API reference: <http://localhost:8000/api/docs>. The Compose database password is for local development only. Do not use the example credentials or a development environment for production.

## Run backend without Docker

Requires Python 3.12+ and a PostgreSQL service, or use SQLite for local API development.

```sh
npm ci
npm run build:web
cp .env.example backend/.env
cd backend
python -m venv .venv
. .venv/bin/activate
python -m pip install -e ".[test]"
export DATABASE_URL="sqlite:///./fitai.db"
export JWT_SECRET="replace-this-with-a-long-local-secret"
export FDC_API_KEY="" # Optional; food lookup is unavailable until configured.
alembic upgrade head
uvicorn fitai.main:app --reload
```

The browser UI is served from the same origin. To run tests:

```sh
cd backend
pytest
```

## Configuration

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | SQLAlchemy URL; local default is SQLite, Compose uses PostgreSQL. |
| `JWT_SECRET` | HMAC signing key for access tokens. Use a secret manager in deployed environments. |
| `FDC_API_KEY` | Server-only USDA FoodData Central API key. |
| `FDC_API_URL` | FoodData Central API base URL; defaults to the USDA endpoint. |
| `CORS_ORIGINS` | Comma-separated exact browser origins allowed by the API. |
| `ENVIRONMENT` | Deployment environment label. |
| `FIREBASE_PROJECT_ID` | Firebase project used for ID-token verification; when set, Firebase Auth is the only accepted API authentication method. |
| `FIREBASE_API_KEY`, `FIREBASE_AUTH_DOMAIN`, `FIREBASE_STORAGE_BUCKET`, `FIREBASE_MESSAGING_SENDER_ID`, `FIREBASE_APP_ID` | Public Firebase web-app configuration, supplied by Firebase Console. |
| `FIREBASE_MEASUREMENT_ID` | Optional public measurement identifier; Analytics is not initialized. |
| `FIREBASE_AUTH_EMULATOR_HOST` | Optional host:port used by the local Auth emulator and Admin SDK. Leave blank for real Firebase Auth. |

Never put credentials in frontend code or commit `.env` files.

## Current gaps

This is not yet a release-ready product. Firebase Auth handles password reset and email verification, but the platform still lacks account deletion/export workflows, rate limiting, consent records, role administration, nutrition dataset import/licensing review, recipes, AI/Ria, image recognition, workout planning, diet planning, health/device integrations, push notifications, coaching, community, subscriptions/payments, professional/admin web apps, mobile Android/iOS clients, telemetry, backups, and production deployment. Do not represent these as operational. No AI provider or payment/device service is called. Firebase Authentication is not live-verified until project settings and backend ADC credentials are configured.

## Documentation

- [Architecture and API scope](docs/ARCHITECTURE.md)
- [Deployment and operations](docs/DEPLOYMENT.md)
- [Firebase Authentication setup](docs/FIREBASE_SETUP.md)
- [Privacy and security notes](SECURITY.md)
- [Contributing](CONTRIBUTING.md)

# Deployment and operations

## Local Compose

Copy `.env.example` to `.env`, replace `JWT_SECRET` with a unique random secret, and run `docker compose up --build`. Compose starts PostgreSQL, waits for its health check, runs Alembic migrations in the API container and starts Uvicorn on port 8000.

## Production blockers

Do not expose the current setup as a production health platform. Before deployment, configure managed PostgreSQL with TLS and tested backups; secret-manager-backed credentials; HTTPS termination; production CORS origins; rate limits and abuse monitoring; secure browser session/token storage; refresh/revocation and account recovery; email verification; user deletion/export/consent flows; retention policies; security review; dependency/image scanning; monitoring and alerting; and incident/recovery procedures. The Compose database password default is development-only.

## USDA setup

Obtain an API key from USDA FoodData Central and inject it as `FDC_API_KEY` into the backend runtime. The key must remain server-side. The service returns a clear `503` until configured and a `502` if the provider is unavailable. Test actual provider access and evaluate record coverage, licensing/attribution, update cadence and data quality for intended regions before product release.

## Firebase Authentication

See [Firebase setup](FIREBASE_SETUP.md) for Firebase Console setup, ADC, emulator, migration, and account linking. Production startup requires `FIREBASE_PROJECT_ID` and complete public web configuration. The backend additionally needs ADC with Firebase Auth verification/revocation permissions. Never provide Admin credentials to the browser. `firebase.json` configures the Auth emulator only; Hosting and production deploy targets are intentionally not configured.

## Mobile and CI

No Android or iOS application, release signing, or app-store workflow exists yet. The GitHub Actions workflow currently installs the Python package, runs the API/unit tests, and applies the Alembic migration to a temporary SQLite database. It is not a deployment pipeline.

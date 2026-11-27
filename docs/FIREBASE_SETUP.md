# Firebase Authentication setup

FitAI uses Firebase Authentication for browser email/password identity and verification. FastAPI verifies Firebase ID tokens; PostgreSQL remains the authoritative store for FitAI user IDs, profiles and nutrition data. The app does not use Firestore, Firebase Storage, FCM or Analytics at this stage.

## 1. Configure the Firebase Console

For project `fitai-a96d6`:

1. Open the Firebase Console and confirm you have access to the project.
2. In **Authentication → Sign-in method**, enable **Email/Password**.
3. In **Authentication → Settings → Authorized domains**, add `localhost` and `127.0.0.1` for local browser development. Add the actual application hostname before deployment.
4. Configure a minimum 12-character password policy to match the browser form, and enable email-enumeration protection where available.
5. Review the email verification and password reset templates, sender identity and allowed action URL domains.
6. In **Project settings → General → Your apps**, verify the registered web app matches the configuration in `.env.example`.
7. Restrict the web API key in Google Cloud according to Firebase's current guidance without breaking Firebase Authentication requests. The web API key, app ID, project ID, auth domain and measurement ID are public client identifiers; they are not Admin credentials. Analytics is not initialized by FitAI.
8. Keep production, staging and development Firebase projects separate. Do not use the development project for real health data.

The credentials included in `.env.example` came from the user-provided Firebase web configuration. They are public client configuration. No Firebase service-account private key is included.

## 2. Configure local environment

```sh
cp .env.example .env
cp .env.example backend/.env
```

`.env` is read by Docker Compose from the repository root; `backend/.env` is read by Pydantic Settings when running the API from `backend/`. Both paths are ignored by Git.

For Admin SDK credentials, Firebase CLI login and Application Default Credentials are separate:

Use Node.js 24 for the current Firebase CLI release:

```sh
npm install --global firebase-tools
firebase login
firebase use fitai-a96d6
gcloud auth application-default login
```

`gcloud` must be installed separately. Alternatively, set `GOOGLE_APPLICATION_CREDENTIALS` to a service-account JSON file stored outside this repository. Grant only the Firebase Authentication permissions required to verify tokens and check revocation. Never commit or copy this private key into `.env`, the frontend, Docker image, or GitHub.

The repository already contains `firebase.json` and `.firebaserc`; do not rerun `firebase init` and overwrite these settings. CLI login is needed for project management/deployment, not to compile the web client. The application uses a locally bundled Firebase Web SDK (`npm ci && npm run build:web`), not a globally installed CLI package.

The API uses `check_revoked=True`; this requires working Admin credentials and a reachable Firebase Auth project. Missing credentials/provider access returns an explicit service error instead of trusting an unverified token. In production, set `ENVIRONMENT=production`, use a secret manager/ADC, configure all Firebase web settings, and replace the development JWT secret (even though Firebase mode does not issue app JWTs).

For Docker Compose development after configuring ADC, expose its path to Compose so it can mount the credential file read-only:

```sh
export GOOGLE_APPLICATION_CREDENTIALS="$HOME/.config/gcloud/application_default_credentials.json"
docker compose up --build
```

Without that host path, Compose mounts `/dev/null`; Firebase token verification will report a configuration/service error rather than accepting the token. Do not use a developer ADC file as a production deployment credential.

## 3. Migrate the database

Apply the additive Alembic migration before starting the Firebase-enabled backend:

```sh
cd backend
alembic upgrade head
```

Migration `0002_firebase_auth` adds a nullable unique Firebase UID column and makes the old password hash nullable. Existing UUIDs, password hashes, profiles and meal records are retained. When a Firebase user presents a verified email matching an existing user, FitAI links the Firebase UID to that row; it does not replace the UUID or delete existing data. The old password login endpoint is disabled while `FIREBASE_PROJECT_ID` is set. The user must sign in to Firebase with the verified matching email to link their existing account.

Take a tested database backup before applying migrations to any database containing real user data. Do not downgrade after Firebase-only users have been created: the downgrade requires non-null password hashes and would fail rather than erase or invent passwords.

## 4. Start the app

With Firebase web settings in `.env`, start the local API (PostgreSQL using Compose, or SQLite for development) and visit `http://localhost:8000`. The browser loads public configuration from `GET /api/v1/config/firebase`. Register through Firebase, verify the email from the Firebase action email, then click **I've verified my email — continue**.

The browser uses Firebase's modular Web SDK, bundled locally from the pinned npm dependencies. It sends Firebase ID tokens to FastAPI as bearer tokens. FastAPI verifies signature, project, expiry and revocation before resolving a user. The browser does not receive Admin credentials or an app-issued FitAI token in Firebase mode.

## 5. Optional Auth Emulator

`firebase.json` configures only the Authentication emulator on port `9099`; no Firestore or Storage emulators are configured.

```sh
firebase emulators:start --only auth --project fitai-a96d6
```

In the API process environment, set:

```sh
FIREBASE_AUTH_EMULATOR_HOST=127.0.0.1:9099
```

The same value enables the browser SDK's emulator connection through the public config endpoint. Do not set emulator variables in staging or production. The emulator does not prove that the real Firebase project, templates, authorized domains, Admin IAM permissions or production email delivery are configured.

## 6. Deploying

Firebase Hosting is not configured. The existing app serves both its browser UI and FastAPI endpoints from one origin, and the backend has not been deployed to a production API host. `firebase deploy` is intentionally not run/configured: publishing only the static page would leave protected APIs unavailable or misrouted. First select and secure a backend hosting target, configure production database, secrets, CORS, domain and Firebase credentials, then decide whether Firebase Hosting should proxy to that backend.

No real Firebase login, email delivery, Firebase Admin token verification, or production deployment is claimed until tested against the actual project and an authorized account.

## Troubleshooting

- **Firebase: Error (auth/operation-not-allowed):** enable Email/Password in Firebase Console.
- **auth/unauthorized-domain:** add the current hostname to Firebase Auth authorized domains.
- **API returns 503 during session creation:** configure Application Default Credentials and required Firebase Auth permissions for the backend process.
- **API rejects Firebase token:** ensure browser config and backend `FIREBASE_PROJECT_ID` identify the same project, and the user has verified their email.
- **Emulator connection refused:** start the Auth emulator and ensure `FIREBASE_AUTH_EMULATOR_HOST` is correct for both the browser and backend network namespaces.

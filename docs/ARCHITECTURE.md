# Architecture (current implementation)

FitAI currently uses a single FastAPI service, SQLAlchemy 2, Alembic migrations and PostgreSQL in Docker Compose. SQLite is supported for local development and tests. The same service serves a small responsive browser client and versioned JSON routes under `/api/v1`. OpenAPI is available at `/api/docs`.

## Implemented request paths

- Registration hashes a password with Argon2; login issues an HS256 access token with a configured short expiry. Protected APIs resolve the token subject to a database user on each request.
- Profile writes are scoped to the authenticated user. Optional fields include goal, height, weight, activity level, dietary preferences and allergy notes.
- Food search and record lookup call USDA FoodData Central from the backend using a server-side key. Four macro values are mapped from USDA nutrient IDs. Meal logging re-fetches the record, applies a Decimal portion multiplier relative to 100 g, rounds half-up to 0.01, and stores the food source and calculated snapshot with the user's meal.
- Daily summaries select only meals owned by the authenticated account and aggregate stored snapshots.

## Persistence

The initial Alembic revision creates `users`, `user_profiles`, `meals`, and `meal_items`, with ownership foreign keys and indexes. Run migrations with `alembic upgrade head`; the service intentionally does not create tables at import/startup.

## API routes

- `POST /api/v1/auth/register`
- `POST /api/v1/auth/login`
- `GET /api/v1/users/me`
- `GET|PATCH /api/v1/users/me/profile`
- `GET /api/v1/foods?q=...`
- `POST|GET /api/v1/meals`
- `GET /api/v1/health/summary`
- `GET /api/v1/health`

All private user and nutrition endpoints require a bearer access token. Food lookup is an external dependency, not a local seeded or simulated dataset.

## Deliberate limitations

This architecture is an initial vertical slice, not the full target architecture. The client stores its short-lived bearer token in browser local storage and should be replaced with a secure session design before a public production release. The service currently has no refresh tokens, user role model, email flows, request throttling, background worker, Redis, object storage, model provider abstraction, device adapters, payment processor, observability or mobile shell. The USDA API is not a curated India-specific nutrition dataset; coverage and record quality vary.

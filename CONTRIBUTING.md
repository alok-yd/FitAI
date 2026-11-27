# Contributing

## Development setup

Use Python 3.12 or later. From `backend`, install `python -m pip install -e ".[test]"`, set `DATABASE_URL` and `JWT_SECRET`, run `alembic upgrade head`, then launch `uvicorn fitai.main:app --reload`. USDA lookup additionally requires a server-side `FDC_API_KEY`.

## Changes

- Keep user data ownership enforced in API queries, not only in the interface.
- Use Alembic revisions for schema changes; do not rely on `create_all` for application startup.
- Store provider source and calculated snapshots for nutrition records; don't invent nutrition values to fill missing data.
- Add focused tests for API behavior, access control and nutrition calculations.
- Never commit secrets, user health records, or `.env` files.
- Run `pytest` in `backend` before opening a change.

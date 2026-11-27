# Security and privacy

## Reporting

Do not report vulnerabilities in public issues. Contact the repository owner privately through GitHub's security advisory process.

## Current safeguards

- Passwords are Argon2 hashed, not stored in plaintext.
- API access tokens are signed and expire after a configurable 30 minutes by default.
- Private endpoints derive the user identity from a verified bearer token; meal queries filter by that user ID.
- SQLAlchemy parameterizes database operations; request bodies use Pydantic validation.
- The browser API adds basic security headers and the default CORS origin is same-origin.
- USDA credentials are read from backend environment configuration, not browser code.
- Firebase ID tokens are verified by the backend with the configured project and revocation checking when Firebase mode is enabled. FitAI's PostgreSQL UUID remains the owner ID for relational user data.
- Existing account records can be linked only after Firebase reports the matching email as verified; legacy password hashes and linked user records are not deleted by the migration.

## Important limitations

The current implementation is an early-stage slice and is not suitable for real sensitive health data in production. Firebase Authentication is opt-in until configured and verified against the real project. When Firebase mode is disabled, the legacy browser flow still stores app bearer tokens in local storage. The application lacks API rate limiting, formal consent and retention/deletion/export workflows, administrative role controls, security monitoring and an independent security assessment. Do not use production credentials or deploy publicly until these gaps are addressed and a security review has been completed.

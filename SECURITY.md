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

## Important limitations

The current implementation is an early-stage slice and is not suitable for real sensitive health data in production. It lacks refresh token rotation/revocation, rate limiting, email verification/recovery, formal consent and retention/deletion/export workflows, administrative role controls, security monitoring and an independent security assessment. The browser stores bearer tokens in local storage. Do not use production credentials or deploy publicly until these gaps are addressed and a security review has been completed.

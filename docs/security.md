# Security

## Secret handling

Never commit `.env`, real API keys, OAuth client secrets, access tokens, refresh tokens, private keys, or database connection strings. `.gitignore` excludes local environment files. `.env.example` contains variable names and placeholders only.

Set secrets in the local ignored `.env` file for development, and in the hosting provider's secret manager for deployment. Do not paste production secrets into source files, tests, commit messages, logs, or issue descriptions.

## Environment secrets

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | Supabase PostgreSQL connection URI used by SQLAlchemy and Alembic. |
| `INTERNAL_API_TOKEN` | Bearer token protecting the backend's internal Telegram command endpoint. |
| `GOOGLE_CLIENT_ID` | Google OAuth client identifier. |
| `GOOGLE_CLIENT_SECRET` | Google OAuth client secret. |
| `TOKEN_ENCRYPTION_KEY` | Fernet key used to encrypt/decrypt stored OAuth credentials. |

`POSTGRES_PASSWORD` is only for the optional local Docker Compose PostgreSQL service.

Generate a Fernet key locally when setting up the environment:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Use the generated value as `TOKEN_ENCRYPTION_KEY` in your secret store. This command creates a key on the machine where it is run; do not commit the output.

## Current controls

- Internal API authentication uses an HTTP Bearer token and constant-time comparison.
- The internal endpoint fails closed with HTTP 503 when its token is not configured, and HTTP 401 for a missing or incorrect token.
- OAuth state is generated with a cryptographically secure random generator, stored as a SHA-256 hash, expires after 10 minutes, and is marked consumed before exchanging the authorization code.
- YouTube access and refresh tokens are encrypted with Fernet before persistence.
- YouTube OAuth requests only the read-only YouTube and YouTube Analytics scopes.
- Pydantic settings represent sensitive values as `SecretStr` so their values are not casually exposed by model representations.
- Interactive API documentation is disabled when `ENVIRONMENT=production`.

## Deployment requirements

- Use HTTPS for all public endpoints and use the Supabase TLS-enabled database connection URI.
- Set a long, random `INTERNAL_API_TOKEN`; configure the future Telegram adapter with the matching value using its own secret store.
- Keep `TOKEN_ENCRYPTION_KEY` stable and backed up securely. Losing it makes previously encrypted OAuth tokens unreadable.
- Do not rotate the Fernet key without a planned re-encryption procedure for stored credentials. The schema has an encryption-key version field, but automatic key rotation is not implemented.
- Restrict database credentials to the application and migration processes. Do not expose database credentials to the Telegram client or browser.
- Avoid logging authorization headers, OAuth callback codes, raw tokens, database URIs, or encryption keys.

## Known gaps

The Telegram Serverless adapter and its request verification are not implemented yet. The internal bearer token is intended for backend-to-adapter authentication; it is not a substitute for validating Telegram's webhook authenticity at the adapter boundary.

The current readiness endpoint does not check PostgreSQL. There is no implemented key-rotation workflow, rate limiting, audit trail, or production alerting yet. These must be addressed before treating the service as production-hardened.

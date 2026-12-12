# Configuration

The application uses Pydantic Settings in `app/core/config.py`. Environment variable names are case-insensitive and map to the settings fields. A local `.env` file is loaded when present; real values belong in that ignored file or the deployment platform's secret manager.

## Variables

| Variable | Required for | Notes |
| --- | --- | --- |
| `APP_NAME` | Optional | API title and root response. Defaults to `Growth Agent API`. |
| `ENVIRONMENT` | Optional | Use `development` locally and `production` in deployment. Defaults to `development`. |
| `API_PREFIX` | Optional | Versioned API prefix. Defaults to `/api/v1`. |
| `DATABASE_URL` | Supabase / PostgreSQL | SQLAlchemy URL. The current code default is a local Docker PostgreSQL URL; override it with the Supabase PostgreSQL URI before running against Supabase. |
| `INTERNAL_API_TOKEN` | Telegram command endpoint | Bearer token required by `POST /api/v1/telegram/command`. |
| `GOOGLE_CLIENT_ID` | YouTube OAuth | OAuth client ID from Google Cloud Console. |
| `GOOGLE_CLIENT_SECRET` | YouTube OAuth | OAuth client secret from Google Cloud Console. |
| `GOOGLE_REDIRECT_URI` | YouTube OAuth | Must exactly match an authorized redirect URI in the Google OAuth client. Defaults to the local callback URL in `.env.example`. |
| `TOKEN_ENCRYPTION_KEY` | Persisting OAuth tokens | Fernet key used to encrypt credentials before saving them. |
| `LOG_LEVEL` | Optional | Logging level placeholder; application-wide structured logging is not configured yet. |
| `POSTGRES_PASSWORD` | Local Docker only | Password for the optional PostgreSQL service in `docker-compose.yml`. Not used by the Supabase connection. |

## Supabase connection

1. Open the Supabase project dashboard and locate the database connection information.
2. Copy the PostgreSQL connection URI suitable for the environment where the FastAPI app will run.
3. Configure `DATABASE_URL` with that URI using the Psycopg 3 SQLAlchemy driver prefix: `postgresql+psycopg://`.
4. Preserve the Supabase-provided host, port, database, and user details. Ensure TLS is enabled. URL-encode reserved characters in the password.
5. Keep the URI private. Do not add it to GitHub.

The app uses a synchronous SQLAlchemy engine. Choose a Supabase connection option compatible with persistent Psycopg connections from the backend host. If your deployment host has IPv4-only networking, use the Supabase connection option/pooler recommended for that network.

The optional Docker Compose database is only a local development fallback. When `DATABASE_URL` points to Supabase, the app and Alembic use Supabase instead.

## Google OAuth setup

Create a Google OAuth client in Google Cloud Console, enable the YouTube Data API and YouTube Analytics API for the project, and add the exact value of `GOOGLE_REDIRECT_URI` to the OAuth client's authorized redirect URIs. Supply the client ID and secret through environment variables.

The current requested scopes are read-only YouTube channel and YouTube Analytics scopes. A real OAuth flow still needs to be tested with the owner's Google project and consent configuration.

## Secret generation and placement

Generate `TOKEN_ENCRYPTION_KEY` using the command in [Security](security.md). Choose a long random value for `INTERNAL_API_TOKEN`. Set all secret values directly in `.env` locally or in your hosting platform's secret manager. Do not replace the placeholders in the tracked `.env.example` with real credentials.

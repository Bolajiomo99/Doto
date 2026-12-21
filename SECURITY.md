# Security

## Reporting a problem

Please do not open an issue for a security problem. Contact the owner privately through [@Bolajiomo99](https://github.com/Bolajiomo99) with the steps to reproduce it and what it exposes.

## Rules this project follows

1. **Passwords** go to Supabase Auth, which stores only a hash. Doto never stores or logs one.
2. **Secrets** live in `.env` locally and in Railway variables in production. The `Checks` workflow scans the whole git history on every push to `main` and every pull request.
3. **Ownership** is enforced by the database through row level security, not only by the app. Changing an id in a URL or an API request finds nothing.
4. **Traffic** is HTTPS only in production, and session cookies are `Secure`, `HttpOnly` and `SameSite=Lax`.

## If a secret is ever committed

Deleting the line is not enough, because git keeps history.

1. Replace the key first: Supabase dashboard, or Railway variables for `APP_SECRET_KEY`.
2. Redeploy with the new value.
3. Then remove the old value from the code.

# Security policy

## Reporting a vulnerability

Please do not open a public issue. Use GitHub's private vulnerability reporting on this repository (Security tab → "Report a vulnerability") when it is enabled, or contact the author through his GitHub profile: https://github.com/elkouaym.

## Supported versions

Only the latest release receives fixes.

## Security measures in place

- Session in an `HttpOnly`, `SameSite=Strict` cookie (`Secure` in production) and a CSRF token on every write.
- scrypt password hashing, identical answers for unknown e-mails and wrong passwords, sign-in throttling (5 failures per 15 minutes).
- Role- and agency-based authorisation enforced by the services, not the interface.
- Parameterised SQL only; sort columns from a whitelist; request bodies validated with Pydantic (unknown fields rejected); 2 MB request limit; CSV import restricted to `.csv`.
- Content-Security-Policy without inline scripts, `X-Frame-Options: DENY`, `nosniff`, strict referrer and permissions policies, HSTS over HTTPS.
- No secret in the repository: configuration comes from environment variables (`.env.example` documents them); production refuses to start without `SL_SECRET_KEY`.
- Demo mode (one-click demo accounts) is off by default in production.

## Known limitations

- SQLite allows one writer at a time; the sign-in throttle is kept in memory per process.
- There is no multi-factor authentication and no password reset flow in this version.

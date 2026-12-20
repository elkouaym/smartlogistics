# 0006 — Cookie session with a CSRF token

**Status:** accepted · **Date:** 2026-12-20

## Context
A bearer token kept in `localStorage` is readable by any script that runs in the page, which turns any XSS into account theft.

## Decision
The JWT travels in an `HttpOnly`, `SameSite=Strict` cookie (`Secure` in production). Writes must also send the value of a readable `sl_csrf` cookie in the `X-CSRF-Token` header (double submit). The app asks `GET /auth/session` on start-up to know who is signed in.

## Consequences
- Scripts cannot read the session; cross-site requests cannot write.
- The API is meant for the same-origin web app; a mobile client would need a separate token flow.

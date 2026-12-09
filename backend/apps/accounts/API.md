# Accounts API (Module 1) — base URL `http://localhost:8000/api/v1/auth/`

All bodies are JSON. Protected routes need the header `Authorization: Bearer <access>`.
Access token lasts 15 minutes; refresh token 7 days.

| Method | Path | Auth | Body | Success |
|---|---|---|---|---|
| POST | `register/` | no | `email`, `password`, optional `first_name`, `last_name`, `phone` (+E.164) | 201 `{user, access, refresh}` |
| POST | `login/` | no | `email`, `password`, optional `platform` (web/android/ios), `device_name` | 200 `{user, access, refresh}` |
| POST | `token/refresh/` | no | `refresh` | 200 `{access, refresh}` (old refresh token stops working) |
| POST | `logout/` | no | `refresh` | 204 (session revoked) |
| GET | `me/` | yes | — | 200 user object |

## Errors
- `400` field errors, e.g. `{"email": ["An account with this email already exists."]}`, `{"password": [...]}`
- `401` wrong credentials (always `{"detail": "Invalid email or password."}`), bad/expired/reused token, deactivated user
- `429` too many attempts (login 10/min, register 20/hour, refresh 60/min)

## Frontend flow
1. Register or login → store `access` and `refresh`.
2. Send `access` on every call. On a 401, call `token/refresh/` once; save BOTH new tokens; retry.
3. If refresh also fails (401) → send the user to the sign-in page.
4. Sign out → `logout/` with the refresh token, then clear both tokens.

## Test checklist (for QA)
Register: valid, duplicate email (any letter case), weak password, bad email, bad phone, missing fields.
Login: right/wrong password, unknown email, deactivated user, 11 rapid attempts (expect 429).
Tokens: `me/` without token, with garbage, with expired token; refresh twice with the same token (second must be 401); refresh after logout (401).

# Accounts API (Module 1) — base URL `http://localhost:8000/api/v1/auth/`

Bodies are JSON unless stated otherwise. Protected routes need the header `Authorization: Bearer <access>`.
Access token lasts 15 minutes; refresh token 7 days.

## Endpoints

| Method | Path | Auth | Body | Success |
|---|---|---|---|---|
| POST | `register/` | no | `email`, `password`, optional `first_name`, `last_name`, `phone` (+E.164) | 201 `{user, access, refresh}` |
| POST | `login/` | no | `email`, `password`, optional `platform` (web/android/ios), `device_name` | 200 `{user, access, refresh}` |
| POST | `token/refresh/` | no | `refresh` | 200 `{access, refresh}` (old refresh token stops working) |
| POST | `logout/` | no | `refresh` | 204 (session revoked) |
| GET | `me/` | yes | — | 200 user object |
| PATCH | `me/` | yes | any of `first_name`, `last_name`, `date_of_birth`, `gender`, `avatar` (JSON, or multipart when `avatar` is a file) | 200 user object |
| POST | `me/deactivate/` | yes | `password` (required only if the account has a password) | 204 |
| GET | `addresses/` | yes | — | 200 list of address objects (mine, not deleted, defaults first) |
| POST | `addresses/` | yes | address fields (below) | 201 address object |
| GET | `addresses/<id>/` | yes | — | 200 address object |
| PATCH | `addresses/<id>/` | yes | any address fields | 200 address object |
| DELETE | `addresses/<id>/` | yes | — | 204 (soft delete) |
| POST | `addresses/<id>/set-default-shipping/` | yes | — | 200 address object |
| POST | `addresses/<id>/set-default-billing/` | yes | — | 200 address object |
| POST | `password/change/` | yes | `old_password`, `new_password`, `refresh` (this device's refresh token) | 200 `{detail}` |
| POST | `password/forgot/` | no | `email` | 200 `{detail}` (always the same) |
| POST | `password/reset/` | no | `token`, `new_password` | 200 `{detail}` |
| POST | `otp/send/` | no | `phone` (+E.164), `purpose` (`signup` or `login`) | 200 `{detail, expires_in, resend_in}` |
| POST | `otp/verify/` | no | `phone`, `purpose`, `code`, optional `platform`, `device_name` | 201 (signup) / 200 (login) `{user, access, refresh}` |

### User object
```json
{
  "id": "5d795ca4-7823-467a-92f7-87c491e86102",
  "email": "asha@example.com", "phone": "+919876543210",
  "first_name": "Asha", "last_name": "Rao",
  "avatar_url": "http://localhost:8000/media/avatars/<id>/<random>.png",
  "date_of_birth": "1995-04-12", "gender": "female",
  "role": "customer",
  "email_verified_at": null, "phone_verified_at": null,
  "created_at": "2026-12-10T19:03:31.285767Z",
  "has_password": true
}
```
`avatar_url` is an absolute URL, or `null` when there is no avatar. `email` and `phone` can be `null` (a phone/OTP-only
account has no email). `has_password` is `false` for phone/OTP-only accounts: they are not asked for a password when
deactivating and cannot use "change password".

### `PATCH me/` — edit profile
| Field | Rule |
|---|---|
| `first_name`, `last_name` | text, max 100 chars, surrounding spaces trimmed, may be blank |
| `date_of_birth` | `YYYY-MM-DD`; not in the future; not more than 120 years ago; `null` clears it |
| `gender` | `male`, `female`, `other` or `undisclosed`; `null` clears it |
| `avatar` | image file, **JPEG / PNG / WebP only**, max **2 MB**, verified with Pillow. `null` (JSON) or an empty value (multipart) removes it |

- Partial update: send only what changes. `{}` is a valid no-op. `PUT` is not allowed (405).
- **Read-only fields are rejected, not ignored.** Sending `id`, `email`, `phone`, `role`, `avatar_url`,
  `email_verified_at`, `phone_verified_at`, `created_at` or `has_password` returns `400` with
  `{"role": ["This field is read-only."]}` (one entry per offending field) and **nothing is saved**.
  Unknown fields that are not in that list are silently ignored.
- Avatar files are stored at `MEDIA_ROOT/avatars/<user id>/<random>.<jpg|png|webp>`. The extension comes from the
  detected image format; the client's file name is never used. Replacing or removing the avatar deletes the old file.
  The database column `users.avatar_url` stores the relative path (`avatars/<id>/<file>`); the API turns it into
  an absolute URL. In development Django serves `/media/`; in production serve `MEDIA_ROOT` from the web server.
- Upload example (PowerShell): `curl.exe -X PATCH http://localhost:8000/api/v1/auth/me/ -H "Authorization: Bearer $ACCESS" -F "first_name=Asha" -F "avatar=@C:\pics\me.png;type=image/png"`
- Remove avatar (multipart): `-F "avatar="`. Remove avatar (JSON): `{"avatar": null}`.

### `POST me/deactivate/`
Sets `is_active=false` and `deleted_at=now`, revokes **every** session of the user, returns `204`. The account can no
longer sign in and its existing access tokens stop working immediately (401). The row is kept (soft delete), so the
email/phone stay reserved.
- Account has a password: `password` is required. Missing → `400 {"password": ["Enter your password to confirm."]}`,
  wrong → `400 {"password": ["Incorrect password."]}`.
- Phone/OTP-only account (no password): send `{}`.

## Address book
`<id>` is the address `id` (a UUID). Every query is filtered by the signed-in user and `deleted_at IS NULL`, so an
address that belongs to someone else, was deleted, or does not exist is always `404 {"detail": "No Address matches the given query."}`
— never 403, so existence is never revealed. `PUT` is not allowed (405).

### Address object
```json
{
  "id": "…uuid…", "label": "Home", "full_name": "Asha Rao", "phone": "+919876543210",
  "line1": "12 MG Road", "line2": null, "landmark": "Near the metro", "city": "Bengaluru",
  "state": "Karnataka", "state_code": "29", "postal_code": "560001", "country_code": "IN",
  "address_type": "both", "delivery_instructions": null, "gstin": null,
  "is_default_shipping": true, "is_default_billing": true,
  "created_at": "…", "updated_at": "…"
}
```
| Field | Required on create | Rule |
|---|---|---|
| `full_name` | yes | max 150 |
| `phone` | yes | E.164 (`+919876543210`) or a 10-digit Indian mobile starting 6-9 (stored as `+91…`); spaces and hyphens are removed |
| `line1` | yes | max 255 |
| `line2`, `landmark` | no | max 255 |
| `city`, `state` | yes | max 100 |
| `state_code` | yes | GST state code: `01`–`38`, `97` or `99` |
| `postal_code` | yes | exactly 6 digits, first digit 1–9 |
| `country_code` | no | only `IN` (default) |
| `address_type` | no | `shipping`, `billing` or `both` (default `both`) |
| `label` | no | max 50 (e.g. Home, Office) |
| `delivery_instructions` | no | max 500 |
| `gstin` | no | 15-character GSTIN (uppercased automatically); its first 2 digits must equal `state_code` |

Surrounding spaces are stripped; a blank optional field is stored as `null`.
`is_default_shipping`, `is_default_billing`, `id`, `created_at`, `updated_at` are read-only and ignored if sent;
defaults change only through the rules below.

### Default shipping / billing rules
- At most one default shipping and one default billing per user (enforced in the database and by a per-user lock).
- A shipping default needs `address_type` `shipping` or `both`; a billing default needs `billing` or `both`.
  `set-default-*` on a non-matching address → `400 {"address_type": ["…"]}`.
- The first address becomes the default for every kind it is eligible for. A later address never steals a default.
- Changing `address_type` so that a default becomes invalid moves that default to the most recently created eligible
  address, or clears it if there is none. Changing it so an address becomes eligible for a kind with no default makes it the default.
- Deleting a default promotes the most recently created remaining eligible address.
- List order: default shipping, default billing, then newest first.

## Passwords
### `POST password/change/`
Body: `old_password`, `new_password`, `refresh` (the refresh token of the device that is changing it).
Checks the old password, Django's password validators (including similarity to the user's email/name) and that the new
password differs from the old one. All the user's other sessions are revoked; the session behind `refresh` stays valid.
Errors (400): `{"old_password": ["Incorrect password."]}`, `{"new_password": [...]}`,
`{"refresh": ["This session is not valid. Please sign in again."]}` (invalid, revoked, or belongs to another user).
A phone-only account (no password) gets `{"old_password": ["This account has no password yet. …"]}`.
Note: access tokens of the other devices stay valid until they expire (max 15 minutes); they cannot be refreshed.
Rate limit: 10/hour.

### `POST password/forgot/`
Always `200 {"detail": "If an account exists for that email, we have sent a link to reset the password."}`, whether or
not the email exists. For an active account it emails `{FRONTEND_URL}/reset-password?token=<raw token>` (valid 1 hour,
single use) and invalidates the user's earlier unused links. Only a SHA-256 hash of the token is stored.
In development the email is printed in the terminal running `runserver`. Rate limit: 5/hour per IP. An invalid email format is a `400`.

### `POST password/reset/`
Body: `token`, `new_password`. Unknown, used and expired tokens all return the same
`400 {"detail": "This reset link is invalid or has expired. Please request a new one."}`.
A weak password returns `400 {"new_password": [...]}` and the token stays usable. On success the password is set, the token
is marked used and **all** sessions of the user are revoked (the user must sign in again). Rate limit: 10/hour per IP.

## Phone OTP
### `POST otp/send/`
Body: `phone` (E.164, e.g. `+919876543210`), `purpose` = `signup` or `login`.
- Always `200 {"detail": "...", "expires_in": 300, "resend_in": 60}` on success.
- `signup` for a phone that already has an account → `400 {"phone": ["An account with this phone number already exists."]}`.
- `login` for an unknown or deactivated phone → the **same** 200 (and the same 429 timing), but no SMS is sent.
- A second send for the same phone + purpose within 60 s → `429 {"detail": "...", "retry_after": <seconds>}` plus a `Retry-After` header.
- SMS provider failure → `503 {"detail": "..."}` (the user may retry at once).
- The code is 6 digits, valid 5 minutes, stored only as an HMAC-SHA256 hash. Only the latest code works. Rate limit: 10/hour per IP.
- Development: the SMS is printed in the terminal (`SMS_PROVIDER=apps.accounts.sms.ConsoleSmsProvider`). To use a real
  service, write a subclass of `apps.accounts.sms.SmsProvider` and put its dotted path in `SMS_PROVIDER`.

### `POST otp/verify/`
Body: `phone`, `purpose`, `code` (6 digits), optional `platform` (web/android/ios), `device_name`.
- `signup`: creates a customer with only a phone (no password, `phone_verified_at` set) → `201 {user, access, refresh}`.
- `login`: signs the existing user in (sets `phone_verified_at` if empty and `last_login`) → `200 {user, access, refresh}`.
- A wrong code → `400 {"code": ["Incorrect code. 3 attempts left."]}`. After 5 wrong attempts the code is dead:
  `400 {"code": ["Too many incorrect attempts. Request a new code."]}` (even the right code no longer works).
- Expired, already used, superseded, or never sent → `400 {"code": ["This code has expired or is no longer valid. Request a new one."]}`.
- Wrong format (not 6 digits) → `400 {"code": ["Enter the 6-digit code."]}` and no attempt is used.
- Signup where the phone got registered in the meantime → `400 {"phone": [...]}`. Rate limit: 30/hour per IP.

## Roles and guards (backend)
`common/permissions.py` provides `IsCustomer`, `IsSeller`, `IsStaffOrAdmin`, `IsAdmin` and `IsOwner` (object-level,
`obj.user_id == request.user.id`). All require an authenticated, active, non-deleted user. Anonymous → `401`;
wrong role → `403 {"detail": "You do not have permission to perform this action."}`.
Roles: `customer` (default for everyone who registers), `seller`, `staff`, `admin`. A role can never be set through the API.

## Errors
One shape everywhere:
- `400` field errors: `{"field": ["message", ...]}`, e.g. `{"email": ["An account with this email already exists."]}`
- everything else: `{"detail": "message"}`
- `401` not signed in / bad, expired or revoked token / deactivated user. Wrong credentials on login are always `{"detail": "Invalid email or password."}`
- `403` signed in but the role is not allowed
- `405` method not allowed
- `404` not found (also: someone else's address)
- `429` too many attempts. The body is `{"detail": "..."}`; the `Retry-After` header (seconds) is always set, and OTP sends also include `retry_after` in the body.
  Rates (per IP, or per user when signed in): login 10/min, register 20/hour, refresh 60/min, deactivate 5/hour,
  password change 10/hour, password forgot 5/hour, password reset 10/hour, OTP send 10/hour, OTP verify 30/hour
- `503` SMS provider unavailable

## Frontend flow
1. Register or login → store `access` and `refresh`.
2. Send `access` on every call. On a 401, call `token/refresh/` once; save BOTH new tokens; retry.
3. If refresh also fails (401) → send the user to the sign-in page.
4. Sign out → `logout/` with the refresh token, then clear both tokens.
5. Profile save → `PATCH me/` (JSON for text fields; `FormData` when an avatar file is included — do not set the
   `Content-Type` header yourself so the browser adds the multipart boundary). Replace the stored user with the response.
6. Deactivate → `POST me/deactivate/`, on 204 clear both tokens and go to the home page.
7. Addresses → use the list response as the source of truth; after any default/delete action re-fetch the list.
8. Change password → send the stored `refresh` token with the form; keep the user signed in on success.
9. Forgot password → always show the same neutral message. The reset page reads `?token=` from the URL; on a generic
   400 `{"detail"}` show "link invalid or expired" with a link to request a new one; on `{"new_password"}` show the hints.
10. OTP → send (use `resend_in` or `retry_after` for the 60 s countdown) → 6-digit input → verify. Store `access`/`refresh` exactly like login.

## Test checklist (for QA)
Register: valid, duplicate email (any letter case), weak password, bad email, bad phone, missing fields.
Login: right/wrong password, unknown email, deactivated user, 11 rapid attempts (expect 429).
Tokens: `me/` without token, with garbage, with expired token; refresh twice with the same token (second must be 401); refresh after logout (401).
Profile: edit each field; future date of birth; date of birth 121 years ago; gender `robot`; name of 101 characters;
send `role`/`email`/`phone` (expect 400 and no change); no token (401).
Avatar: upload JPEG, PNG, WebP (200); GIF (400); a `.png` that is really text (400); a file over 2 MB (400);
replace (old file removed from `media/avatars/<id>/`); remove with `-F "avatar="`.
Deactivate: no password (400), wrong password (400), correct (204); then old access token → 401, refresh → 401,
login → 401; 6 wrong attempts within an hour → 429; phone-only account with `{}` → 204.
Addresses: create first (both defaults), second (no defaults), set defaults, delete a default (newest eligible promoted),
change type of a default, every validation rule (phone, PIN, state code, GSTIN, GSTIN vs state), 404 for another user's
address on GET / PATCH / DELETE / set-default (and the same 404 as a random id), no token (401).
Change password: wrong old (400), weak new (400), same as old (400), then other device's refresh → 401 and this device's → 200.
Forgot/reset: unknown and known email give the same 200; link works once; expired link; weak password keeps the link usable;
old sessions dead after reset; 6th forgot request in an hour → 429.
OTP: send, wrong code 5 times (then correct code fails), resend within 60 s (429 with retry_after), expired code (5 min),
reuse of a used code, unknown phone on login gives the same 200 and no SMS, signup for a registered phone (400).
Role guards: customer token on a seller/staff/admin view → 403; no token → 401; other user's object via `IsOwner` → 403.
Platform seller: `SELECT * FROM sellers WHERE slug = 'slicko';` returns exactly one row (`is_platform_owned = true`).

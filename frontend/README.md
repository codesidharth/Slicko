# SLICKO Frontend (React + TypeScript + Vite)

Web storefront for SLICKO. Talks to the Django API at `VITE_API_BASE_URL` (default `http://localhost:8000/api/v1`).

## Run

```powershell
npm install
Copy-Item .env.example .env     # optional; default already points at localhost:8000
npm run dev                     # http://localhost:5173
```

Other scripts: `npm run build` (type-check + production build), `npm run lint`.

## Structure (`src/`)

```
src/
├── main.tsx / App.tsx        Entry + all routes (React Router)
├── index.css                 Tailwind v4 theme (SLICKO palette)
├── layouts/                  store-layout (header/footer), account-layout (auth-guarded)
├── pages/
│   ├── auth/                 login, register, forgot-password, reset-password
│   ├── store/                home, products, category, search, cart, help, privacy, terms
│   ├── account/              overview, profile, addresses, security, orders, wishlist
│   └── not-found-page.tsx
├── components/
│   ├── ui/                   shadcn-style primitives (button, input, select, sheet, ...)
│   └── auth/ account/ home/ layout/ forms/ feedback/ motion/
├── context/auth-context.tsx  Session state: login, register, loginWithTokens (OTP), updateUser, logout, refresh bootstrap
├── lib/
│   ├── api/                  client.ts (fetch, FormData, 401 refresh), auth-api.ts, account-api.ts, errors.ts, token-store.ts
│   ├── router.tsx            Link / useRouter / usePathname / useSearchParams helpers
│   └── navigation.ts, validation.ts (mirrors backend rules), gst-states.ts, use-countdown.ts, focus.ts, fixtures.ts, use-page-title.ts, utils.ts
└── types/                    auth.ts, address.ts (mirror the API responses)
```

## Backend contract used

Everything under `/api/v1/auth/` (register, login, refresh, logout, me, profile edit + avatar, deactivate, addresses, change/forgot/reset password, phone OTP). The accurate contract, error shapes and rate limits are in `backend/apps/accounts/API.md`.
Access token is kept in memory; refresh token in sessionStorage (or localStorage with "Keep me signed in").

## Adding a new module's screens

1. Add API calls in `src/lib/api/<module>-api.ts` using `apiRequest` from `client.ts`.
2. Add types in `src/types/`.
3. Add the page in `src/pages/...` and register its route in `src/App.tsx`.
4. Replace the `ModulePending` placeholder and `lib/fixtures.ts` data when the real API exists.

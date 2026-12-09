# SLICKO E-Commerce Platform

SLICKO is an all-in-one e-commerce platform with a responsive web storefront (React) and a backend API (Django REST Framework) on PostgreSQL. The backend is built to serve the web app now and a mobile app later through the same APIs. This repository is maintained by the Python team.

## Modules

| # | Module | What it covers |
|---|---|---|
| 1 | Authentication, Profiles and Addresses | Registration and sign-in (email/password, phone/OTP), password reset, roles (customer, seller, staff, admin), profile, address book |
| 2 | Catalog, Search and Discovery | Categories, products, SKU variants, search, sort, filters, product detail, stock, reviews |
| 3 | Cart, Wishlist and Promotions | Persistent and guest cart, wishlist, coupons, offers, price/tax/discount calculation |
| 4 | Checkout, Payments, Orders and Returns | Checkout, payment integration, order placement, tracking, cancellation, returns and refunds, invoices |
| 5 | Admin, Seller and Inventory | Product and SKU management, inventory, order and return handling, operational dashboards |
| 6 | Notifications and Shared API | Notification triggers, device tokens, consistent API responses and errors |

## Tech Stack

- **Backend:** Python, Django, Django REST Framework
- **Database:** PostgreSQL (required; the schema uses the `citext` extension)
- **Frontend:** React, TypeScript, Vite

## Folder Structure

```
slicko/
├── backend/
│   ├── apps/                 One folder per Django app (created by the team, see below)
│   │   └── __init__.py
│   ├── config/
│   │   ├── settings.py       Project settings
│   │   ├── urls.py           Main URL routes
│   │   ├── asgi.py
│   │   └── wsgi.py
│   ├── .env.example          Environment variable names (no values)
│   ├── manage.py
│   ├── requirements.txt      Python packages
│   ├── slicko_schema.sql     Approved database schema (frozen)
│   └── README.md
├── frontend/
│   ├── public/               Static files
│   ├── src/                  React source code
│   ├── index.html
│   ├── package.json
│   ├── vite.config.ts
│   └── README.md
├── .gitignore
└── README.md
```

Every backend app has the same layout:

```
backend/apps/<app_name>/
├── migrations/
├── __init__.py
├── admin.py
├── apps.py
├── models.py
├── serializers.py
├── tests.py
├── urls.py
└── views.py
```

## Backend Apps

Use only these app names. Each person creates the app for their own module. Ask the Team Lead before creating any other app.

| App | Module | Schema tables it owns |
|---|---|---|
| `accounts` | 1 | users, otp_verifications, password_reset_tokens, auth_sessions, addresses, sellers, seller_members |
| `catalog` | 2 | categories, brands, gst_hsn_codes, gst_rate_rules, products, attributes, attribute_values, product_variants, variant_attribute_values, product_media, inventory, inventory_movements, reviews, review_media, search_queries |
| `cart` | 3 | carts, cart_items, wishlist_items, coupons, coupon_targets, offers, offer_targets |
| `orders` | 4 | shipping_methods, serviceable_pincodes, orders, order_items, order_status_history, inventory_reservations, payments, payment_webhook_events, return_requests, return_request_items, return_request_media, refunds, coupon_redemptions, shipments, shipment_items, shipment_events, invoices |
| `management` | 5 | bulk_import_jobs, audit_logs |
| `notifications` | 6 | device_tokens, notifications, notification_preferences, event_outbox |

## Getting Started

### Backend (run inside `backend/`)

1. Create and activate a virtual environment:
   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   ```
2. Install packages:
   ```powershell
   pip install -r requirements.txt
   ```
3. Create your environment file and fill in the values (ask the Team Lead):
   ```powershell
   Copy-Item .env.example .env
   ```
4. Create the PostgreSQL database and set its connection details in `.env`. Then run migrations:
   ```powershell
   python manage.py migrate
   ```
5. Start the server (runs at http://localhost:8000):
   ```powershell
   python manage.py runserver
   ```

### Frontend (run inside `frontend/`)

```powershell
npm install
npm run dev
```

## Database

- The approved schema is `backend/slicko_schema.sql`. It is the reference for every model. Do not change it without Team Lead approval.
- Tables are created through Django migrations. Do not also run the SQL file on the same database.
- Every model must set the table name from the schema, for example `class Meta: db_table = "addresses"`. Without it Django invents a different name.
- The project uses a custom user model, set as `AUTH_USER_MODEL = "accounts.User"`. Foreign keys to users must use `settings.AUTH_USER_MODEL`, never Django's built-in `User`.
- Prices are stored GST-inclusive. Order lines store the taxable value and the CGST/SGST/IGST split.
- Orders keep a snapshot of the product name, SKU, price, tax and address at purchase time. Never rebuild an old order from the current catalog.

## Creating Your App

Run these inside `backend/` with the virtual environment active (replace `accounts` with your app name):

1. Create the folder and the app:
   ```powershell
   New-Item -ItemType Directory apps\accounts
   python manage.py startapp accounts apps/accounts
   ```
2. Open `apps/accounts/apps.py` and change `name = "accounts"` to `name = "apps.accounts"`.
3. Add `"apps.accounts"` to `INSTALLED_APPS` in `config/settings.py`.
4. Add the app's routes in `config/urls.py`.

## Git Workflow

1. Never push directly to `main`.
2. Create a branch for each task, named like `feature/<module>-<short-description>`, for example `feature/cart-coupon-validation`.
3. Commit small and often, with clear messages that describe what changed.
4. Open a pull request into `main` and get it reviewed before merging.
5. Pull the latest `main` before you start new work.

## Migration Rules

1. Always commit your app's `migrations/` folder.
2. Never edit or delete a migration after it has been applied or pushed.
3. After pulling changes from `main`, run `python manage.py migrate`.
4. If two people create migrations for the same app and Git reports a conflict, tell the Team Lead before fixing it.

## Environment and Secrets

1. Never commit `.env` or any file with passwords, keys or tokens. Only `.env.example` (names only, no values) goes to Git.
2. When you add a new environment variable, add its name to `.env.example` in the same pull request.

## Rules

1. Use only the agreed app names, and ask before creating any other.
2. Apart from creating your own app, do not add, rename or move folders. Put new code inside the existing folders and files.
3. Do not change `backend/slicko_schema.sql` without Team Lead approval.
4. Follow the rules in the Git, Migration and Environment sections above.

## Edge Cases to Test Before Sign-Off

- **Inventory:** two users buying the last unit at the same time, out-of-stock variants, stock restored or not restored on cancellation or return.
- **Pricing and coupons:** expired and invalid codes, minimum cart value, stacking restrictions, rounding of discounts and taxes.
- **Payments and orders:** payment pending, failed or cancelled; duplicate webhooks or callbacks; a user trying to access another user's order or address.
- **Search and filters:** empty results, combined filters, pagination boundaries.

## Definition of Done

A module or feature is complete when:
1. Core functionality and the required validation and error states are implemented and verified.
2. The API behaviour, the frontend screens and the schema all match, with no broken contracts.
3. Its edge cases are tested and documented issues are resolved.
4. Changes are merged into `main` and work correctly after pulling and running migrations.

## Team Lead

<name and contact>. Ask the Team Lead before creating a new app, changing the schema, or resolving migration conflicts.
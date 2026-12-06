# Backend

Every app inside `apps/` has the same files: `models.py`, `serializers.py`, `views.py`, `urls.py`, `admin.py`, `tests.py`.

| App | Module | Schema tables |
|---|---|---|
| `accounts` | 1. Auth, profiles, addresses | users, otp_verifications, password_reset_tokens, auth_sessions, addresses, sellers, seller_members |
| `catalog` | 2. Catalog, search, stock | categories, brands, gst_hsn_codes, gst_rate_rules, products, attributes, attribute_values, product_variants, variant_attribute_values, product_media, inventory, inventory_movements, reviews, review_media, search_queries |
| `cart` | 3. Cart, wishlist, promotions | carts, cart_items, wishlist_items, coupons, coupon_targets, offers, offer_targets |
| `orders` | 4. Checkout, payments, orders, returns | shipping_methods, serviceable_pincodes, orders, order_items, order_status_history, inventory_reservations, payments, payment_webhook_events, return_requests, return_request_items, return_request_media, refunds, coupon_redemptions, shipments, shipment_items, shipment_events, invoices |
| `management` | 5. Admin and seller operations | bulk_import_jobs, audit_logs |
| `notifications` | 6. Mobile and notifications | device_tokens, notifications, notification_preferences, event_outbox |

`common/` holds shared helpers (pagination, standard responses, permissions, errors).
`config/` holds settings and the main `urls.py`.

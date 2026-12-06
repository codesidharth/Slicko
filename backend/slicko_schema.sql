-- =====================================================================
-- SLICKO E-Commerce Platform — Final Database Schema (PostgreSQL 14+)
-- Covers Modules 1-6 of the Python Team spec.
--
-- DESIGN RULES (why this should not need regular changes)
--  1. Seller-ready: every product/order line carries seller_id. Single-store
--     mode = one platform-owned seller row (seeded at the bottom).
--  2. Money = NUMERIC(12,2), currency INR by default. Prices are GST-INCLUSIVE
--     (Indian retail norm); taxable value and CGST/SGST/IGST are stored
--     separately on order lines.
--  3. Orders SNAPSHOT everything (name, SKU, price, tax, address) so later
--     catalog/address edits never change history.
--  4. Inventory: on_hand + reserved (reserve at checkout, commit on payment,
--     release on failure/expiry) + an append-only movement ledger.
--  5. Payments/webhooks are idempotent (unique provider event ids,
--     idempotency keys).
--  6. Status fields use TEXT + CHECK (adding a status = edit a constraint,
--     not a type migration). GST slabs live in data (gst_rate_rules), not code.
--  7. Public IDs (uuid) are exposed to web/mobile; BIGINT ids stay internal.
--  8. Soft delete (deleted_at) on user-facing/catalog entities; financial
--     records are never deleted.
-- =====================================================================

CREATE EXTENSION IF NOT EXISTS citext;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS pgcrypto;   -- gen_random_uuid()

CREATE SEQUENCE order_number_seq START 1;
CREATE SEQUENCE invoice_number_seq START 1;

-- =====================================================================
-- MODULE 1: AUTH, USERS, ADDRESS BOOK
-- =====================================================================

CREATE TABLE users (
    id                  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id           UUID NOT NULL DEFAULT gen_random_uuid() UNIQUE,
    email               CITEXT UNIQUE,
    phone               VARCHAR(15) UNIQUE,                 -- E.164 e.g. +919876543210
    password_hash       VARCHAR(255),                       -- NULL for OTP-only accounts
    first_name          VARCHAR(100) NOT NULL DEFAULT '',
    last_name           VARCHAR(100) NOT NULL DEFAULT '',
    avatar_url          TEXT,
    date_of_birth       DATE,
    gender              TEXT CHECK (gender IN ('male','female','other','undisclosed')),
    role                TEXT NOT NULL DEFAULT 'customer'
                        CHECK (role IN ('customer','seller','staff','admin')),
    is_active           BOOLEAN NOT NULL DEFAULT TRUE,
    email_verified_at   TIMESTAMPTZ,
    phone_verified_at   TIMESTAMPTZ,
    last_login_at       TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at          TIMESTAMPTZ,
    CONSTRAINT users_contact_required CHECK (email IS NOT NULL OR phone IS NOT NULL)
);

CREATE TABLE otp_verifications (
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id       BIGINT REFERENCES users(id) ON DELETE CASCADE,   -- NULL during signup
    target        VARCHAR(255) NOT NULL,                           -- phone or email
    channel       TEXT NOT NULL CHECK (channel IN ('sms','email')),
    purpose       TEXT NOT NULL CHECK (purpose IN ('signup','login','password_reset','phone_change','email_change')),
    code_hash     VARCHAR(255) NOT NULL,
    attempts      SMALLINT NOT NULL DEFAULT 0,
    expires_at    TIMESTAMPTZ NOT NULL,
    consumed_at   TIMESTAMPTZ,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_otp_target ON otp_verifications (target, purpose, created_at DESC);

CREATE TABLE password_reset_tokens (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id      BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash   VARCHAR(255) NOT NULL UNIQUE,
    expires_at   TIMESTAMPTZ NOT NULL,
    used_at      TIMESTAMPTZ,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- JWT refresh-token tracking (revocation / device sessions)
CREATE TABLE auth_sessions (
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id       BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    jti           VARCHAR(64) NOT NULL UNIQUE,
    device_name   VARCHAR(150),
    platform      TEXT CHECK (platform IN ('web','android','ios')),
    ip_address    INET,
    user_agent    TEXT,
    expires_at    TIMESTAMPTZ NOT NULL,
    revoked_at    TIMESTAMPTZ,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_auth_sessions_user ON auth_sessions (user_id) WHERE revoked_at IS NULL;

CREATE TABLE addresses (
    id                      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id               UUID NOT NULL DEFAULT gen_random_uuid() UNIQUE,
    user_id                 BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    label                   VARCHAR(50),                         -- Home / Office
    full_name               VARCHAR(150) NOT NULL,
    phone                   VARCHAR(15) NOT NULL,
    line1                   VARCHAR(255) NOT NULL,
    line2                   VARCHAR(255),
    landmark                VARCHAR(255),
    city                    VARCHAR(100) NOT NULL,
    state                   VARCHAR(100) NOT NULL,
    state_code              CHAR(2) NOT NULL,                    -- GST state code (29 = Karnataka)
    postal_code             VARCHAR(10) NOT NULL,
    country_code            CHAR(2) NOT NULL DEFAULT 'IN',
    address_type            TEXT NOT NULL DEFAULT 'both' CHECK (address_type IN ('shipping','billing','both')),
    is_default_shipping     BOOLEAN NOT NULL DEFAULT FALSE,
    is_default_billing      BOOLEAN NOT NULL DEFAULT FALSE,
    delivery_instructions   TEXT,
    gstin                   VARCHAR(15),                         -- optional, for B2B billing
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at              TIMESTAMPTZ
);
CREATE INDEX idx_addresses_user ON addresses (user_id) WHERE deleted_at IS NULL;
CREATE UNIQUE INDEX uq_addresses_default_ship ON addresses (user_id) WHERE is_default_shipping AND deleted_at IS NULL;
CREATE UNIQUE INDEX uq_addresses_default_bill ON addresses (user_id) WHERE is_default_billing AND deleted_at IS NULL;

-- Sellers (single-store mode = one platform-owned row, seeded at the bottom)
CREATE TABLE sellers (
    id                  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id           UUID NOT NULL DEFAULT gen_random_uuid() UNIQUE,
    owner_user_id       BIGINT REFERENCES users(id) ON DELETE RESTRICT,
    business_name       VARCHAR(200) NOT NULL,
    display_name        VARCHAR(200) NOT NULL,
    slug                VARCHAR(220) NOT NULL UNIQUE,
    gstin               VARCHAR(15) UNIQUE,
    pan                 VARCHAR(10),
    state_code          CHAR(2),                                 -- origin state for IGST vs CGST/SGST
    support_email       CITEXT,
    support_phone       VARCHAR(15),
    pickup_address      JSONB,
    commission_rate     NUMERIC(5,2) NOT NULL DEFAULT 0 CHECK (commission_rate BETWEEN 0 AND 100),
    status              TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','active','suspended','closed')),
    is_platform_owned   BOOLEAN NOT NULL DEFAULT FALSE,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT sellers_owner_required CHECK (is_platform_owned OR owner_user_id IS NOT NULL)
);

-- Staff/members of a seller account (role guards for seller panel)
CREATE TABLE seller_members (
    seller_id    BIGINT NOT NULL REFERENCES sellers(id) ON DELETE CASCADE,
    user_id      BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    member_role  TEXT NOT NULL DEFAULT 'staff' CHECK (member_role IN ('owner','manager','staff')),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (seller_id, user_id)
);

-- =====================================================================
-- MODULE 2: CATALOG, SEARCH & DISCOVERY
-- =====================================================================

CREATE TABLE categories (
    id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    parent_id      BIGINT REFERENCES categories(id) ON DELETE RESTRICT,
    name           VARCHAR(150) NOT NULL,
    slug           VARCHAR(180) NOT NULL UNIQUE,
    path           TEXT NOT NULL,                                -- materialized path e.g. '/3/17/45/'
    depth          SMALLINT NOT NULL DEFAULT 0,
    description    TEXT,
    image_url      TEXT,
    sort_order     INTEGER NOT NULL DEFAULT 0,
    is_active      BOOLEAN NOT NULL DEFAULT TRUE,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_categories_parent ON categories (parent_id);
CREATE INDEX idx_categories_path ON categories (path text_pattern_ops);   -- subtree queries: path LIKE '/3/17/%'

CREATE TABLE brands (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name        VARCHAR(150) NOT NULL UNIQUE,
    slug        VARCHAR(180) NOT NULL UNIQUE,
    logo_url    TEXT,
    is_active   BOOLEAN NOT NULL DEFAULT TRUE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- GST: HSN master + rate rules (slab-based so rate changes are data, not code)
CREATE TABLE gst_hsn_codes (
    code          VARCHAR(8) PRIMARY KEY,
    description   TEXT NOT NULL,
    is_active     BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE gst_rate_rules (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    hsn_code        VARCHAR(8) NOT NULL REFERENCES gst_hsn_codes(code),
    min_unit_price  NUMERIC(12,2) NOT NULL DEFAULT 0,            -- price slab (inclusive lower bound)
    max_unit_price  NUMERIC(12,2),                               -- NULL = no upper bound
    gst_rate        NUMERIC(5,2) NOT NULL CHECK (gst_rate >= 0),  -- total GST % (e.g. 18.00)
    cess_rate       NUMERIC(5,2) NOT NULL DEFAULT 0,
    effective_from  DATE NOT NULL,
    effective_to    DATE,
    CHECK (max_unit_price IS NULL OR max_unit_price > min_unit_price)
);
CREATE INDEX idx_gst_rules_lookup ON gst_rate_rules (hsn_code, effective_from);

CREATE TABLE products (
    id                  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id           UUID NOT NULL DEFAULT gen_random_uuid() UNIQUE,
    seller_id           BIGINT NOT NULL REFERENCES sellers(id) ON DELETE RESTRICT,
    category_id         BIGINT NOT NULL REFERENCES categories(id) ON DELETE RESTRICT,
    brand_id            BIGINT REFERENCES brands(id) ON DELETE SET NULL,
    name                VARCHAR(255) NOT NULL,
    slug                VARCHAR(280) NOT NULL UNIQUE,
    short_description   VARCHAR(500),
    description         TEXT,
    specifications      JSONB NOT NULL DEFAULT '{}'::jsonb,       -- display-only key/value specs
    hsn_code            VARCHAR(8) REFERENCES gst_hsn_codes(code),
    status              TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','active','inactive','archived')),
    is_returnable       BOOLEAN NOT NULL DEFAULT TRUE,
    return_window_days  SMALLINT NOT NULL DEFAULT 7 CHECK (return_window_days >= 0),
    is_cod_available    BOOLEAN NOT NULL DEFAULT TRUE,
    avg_rating          NUMERIC(3,2) NOT NULL DEFAULT 0,          -- denormalised from reviews
    rating_count        INTEGER NOT NULL DEFAULT 0,
    sales_count         INTEGER NOT NULL DEFAULT 0,               -- popularity sort
    search_vector       TSVECTOR GENERATED ALWAYS AS (
                            setweight(to_tsvector('english', coalesce(name,'')), 'A') ||
                            setweight(to_tsvector('english', coalesce(short_description,'')), 'B')
                        ) STORED,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at          TIMESTAMPTZ
);
CREATE INDEX idx_products_category ON products (category_id) WHERE deleted_at IS NULL AND status = 'active';
CREATE INDEX idx_products_brand ON products (brand_id) WHERE deleted_at IS NULL;
CREATE INDEX idx_products_seller ON products (seller_id) WHERE deleted_at IS NULL;
CREATE INDEX idx_products_search ON products USING GIN (search_vector);
CREATE INDEX idx_products_name_trgm ON products USING GIN (name gin_trgm_ops);
CREATE INDEX idx_products_popularity ON products (sales_count DESC, avg_rating DESC);

-- Variant option types (Size, Color, Edition ...) and their values
CREATE TABLE attributes (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name            VARCHAR(100) NOT NULL UNIQUE,
    slug            VARCHAR(120) NOT NULL UNIQUE,
    display_type    TEXT NOT NULL DEFAULT 'text' CHECK (display_type IN ('text','color_swatch','image')),
    is_filterable   BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE attribute_values (
    id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    attribute_id   BIGINT NOT NULL REFERENCES attributes(id) ON DELETE CASCADE,
    value          VARCHAR(150) NOT NULL,
    slug           VARCHAR(180) NOT NULL,
    color_hex      CHAR(7),
    sort_order     INTEGER NOT NULL DEFAULT 0,
    UNIQUE (attribute_id, slug)
);

CREATE TABLE product_variants (
    id               BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id        UUID NOT NULL DEFAULT gen_random_uuid() UNIQUE,
    product_id       BIGINT NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    sku              VARCHAR(64) NOT NULL UNIQUE,
    barcode          VARCHAR(64),
    name             VARCHAR(255),                                 -- e.g. "Blue / M"
    mrp              NUMERIC(12,2) NOT NULL CHECK (mrp >= 0),
    selling_price    NUMERIC(12,2) NOT NULL CHECK (selling_price >= 0),   -- GST-inclusive
    cost_price       NUMERIC(12,2) CHECK (cost_price >= 0),
    weight_grams     INTEGER CHECK (weight_grams >= 0),
    length_mm        INTEGER, width_mm INTEGER, height_mm INTEGER,
    is_default       BOOLEAN NOT NULL DEFAULT FALSE,
    is_active        BOOLEAN NOT NULL DEFAULT TRUE,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at       TIMESTAMPTZ,
    CONSTRAINT variant_price_le_mrp CHECK (selling_price <= mrp)
);
CREATE INDEX idx_variants_product ON product_variants (product_id) WHERE deleted_at IS NULL;
CREATE INDEX idx_variants_price ON product_variants (selling_price) WHERE deleted_at IS NULL AND is_active;
CREATE UNIQUE INDEX uq_variants_one_default ON product_variants (product_id) WHERE is_default AND deleted_at IS NULL;

CREATE TABLE variant_attribute_values (
    variant_id           BIGINT NOT NULL REFERENCES product_variants(id) ON DELETE CASCADE,
    attribute_value_id   BIGINT NOT NULL REFERENCES attribute_values(id) ON DELETE RESTRICT,
    PRIMARY KEY (variant_id, attribute_value_id)
);
CREATE INDEX idx_vav_value ON variant_attribute_values (attribute_value_id);

CREATE TABLE product_media (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id   BIGINT NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    variant_id   BIGINT REFERENCES product_variants(id) ON DELETE CASCADE,   -- NULL = shared by all variants
    media_type   TEXT NOT NULL DEFAULT 'image' CHECK (media_type IN ('image','video')),
    url          TEXT NOT NULL,
    thumbnail_url TEXT,
    alt_text     VARCHAR(255),
    sort_order   INTEGER NOT NULL DEFAULT 0,
    is_primary   BOOLEAN NOT NULL DEFAULT FALSE,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_media_product ON product_media (product_id, sort_order);

-- Inventory: availability = quantity_on_hand - quantity_reserved
CREATE TABLE inventory (
    variant_id           BIGINT PRIMARY KEY REFERENCES product_variants(id) ON DELETE CASCADE,
    quantity_on_hand     INTEGER NOT NULL DEFAULT 0 CHECK (quantity_on_hand >= 0),
    quantity_reserved    INTEGER NOT NULL DEFAULT 0 CHECK (quantity_reserved >= 0),
    low_stock_threshold  INTEGER NOT NULL DEFAULT 5 CHECK (low_stock_threshold >= 0),
    allow_backorder      BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT inventory_reserved_le_onhand CHECK (allow_backorder OR quantity_reserved <= quantity_on_hand)
);
-- Atomic reserve pattern (no oversell, no race):
--   UPDATE inventory SET quantity_reserved = quantity_reserved + :n
--   WHERE variant_id = :v AND quantity_on_hand - quantity_reserved >= :n;   -- 0 rows => out of stock

CREATE TABLE inventory_movements (          -- append-only ledger
    id               BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    variant_id       BIGINT NOT NULL REFERENCES product_variants(id) ON DELETE RESTRICT,
    change_qty       INTEGER NOT NULL CHECK (change_qty <> 0),
    on_hand_after    INTEGER NOT NULL,
    reason           TEXT NOT NULL CHECK (reason IN (
                        'purchase','sale','cancellation_restock','return_restock','return_no_restock',
                        'manual_adjustment','damage','correction','initial')),
    reference_type   VARCHAR(30),               -- 'order','return_request','bulk_import'
    reference_id     BIGINT,
    note             TEXT,
    created_by       BIGINT REFERENCES users(id) ON DELETE SET NULL,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_inv_mov_variant ON inventory_movements (variant_id, created_at DESC);

CREATE TABLE reviews (
    id                  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id          BIGINT NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    user_id             BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    order_item_id       BIGINT,                                   -- FK added after order_items
    rating              SMALLINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
    title               VARCHAR(200),
    body                TEXT,
    is_verified_purchase BOOLEAN NOT NULL DEFAULT FALSE,
    status              TEXT NOT NULL DEFAULT 'published' CHECK (status IN ('pending','published','rejected')),
    helpful_count       INTEGER NOT NULL DEFAULT 0,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (product_id, user_id)
);
CREATE INDEX idx_reviews_product ON reviews (product_id, created_at DESC) WHERE status = 'published';

CREATE TABLE review_media (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    review_id  BIGINT NOT NULL REFERENCES reviews(id) ON DELETE CASCADE,
    url        TEXT NOT NULL
);

-- Search analytics (feeds DA team; powers "no results" reporting)
CREATE TABLE search_queries (
    id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id        BIGINT REFERENCES users(id) ON DELETE SET NULL,
    session_key    VARCHAR(64),
    query_text     VARCHAR(255) NOT NULL,
    filters        JSONB,
    result_count   INTEGER NOT NULL DEFAULT 0,
    platform       TEXT CHECK (platform IN ('web','android','ios')),
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_search_queries_text ON search_queries (query_text, created_at DESC);

-- =====================================================================
-- MODULE 3: CART, WISHLIST, PROMOTIONS
-- =====================================================================

CREATE TABLE coupons (
    id                      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code                    CITEXT NOT NULL UNIQUE,
    description             TEXT,
    seller_id               BIGINT REFERENCES sellers(id) ON DELETE CASCADE,   -- NULL = platform-wide
    discount_type           TEXT NOT NULL CHECK (discount_type IN ('percentage','fixed_amount','free_shipping')),
    discount_value          NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (discount_value >= 0),
    max_discount_amount     NUMERIC(12,2),                                      -- cap for percentage coupons
    min_order_value         NUMERIC(12,2) NOT NULL DEFAULT 0,
    starts_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at              TIMESTAMPTZ,
    usage_limit_total       INTEGER,
    usage_limit_per_user    INTEGER NOT NULL DEFAULT 1,
    times_used              INTEGER NOT NULL DEFAULT 0,
    first_order_only        BOOLEAN NOT NULL DEFAULT FALSE,
    is_stackable            BOOLEAN NOT NULL DEFAULT FALSE,
    is_active               BOOLEAN NOT NULL DEFAULT TRUE,
    created_by              BIGINT REFERENCES users(id) ON DELETE SET NULL,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (discount_type <> 'percentage' OR discount_value <= 100),
    CHECK (expires_at IS NULL OR expires_at > starts_at)
);

-- Eligibility scope; no rows = applies to everything
CREATE TABLE coupon_targets (
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    coupon_id     BIGINT NOT NULL REFERENCES coupons(id) ON DELETE CASCADE,
    category_id   BIGINT REFERENCES categories(id) ON DELETE CASCADE,
    brand_id      BIGINT REFERENCES brands(id) ON DELETE CASCADE,
    product_id    BIGINT REFERENCES products(id) ON DELETE CASCADE,
    is_exclusion  BOOLEAN NOT NULL DEFAULT FALSE,
    CHECK (num_nonnulls(category_id, brand_id, product_id) = 1)
);
CREATE INDEX idx_coupon_targets_coupon ON coupon_targets (coupon_id);

-- Admin/seller discount & offer setup (automatic price offers, no code needed)
CREATE TABLE offers (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    seller_id       BIGINT REFERENCES sellers(id) ON DELETE CASCADE,
    name            VARCHAR(200) NOT NULL,
    discount_type   TEXT NOT NULL CHECK (discount_type IN ('percentage','fixed_amount')),
    discount_value  NUMERIC(12,2) NOT NULL CHECK (discount_value > 0),
    starts_at       TIMESTAMPTZ NOT NULL,
    ends_at         TIMESTAMPTZ,
    priority        INTEGER NOT NULL DEFAULT 0,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_by      BIGINT REFERENCES users(id) ON DELETE SET NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE offer_targets (
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    offer_id      BIGINT NOT NULL REFERENCES offers(id) ON DELETE CASCADE,
    category_id   BIGINT REFERENCES categories(id) ON DELETE CASCADE,
    brand_id      BIGINT REFERENCES brands(id) ON DELETE CASCADE,
    product_id    BIGINT REFERENCES products(id) ON DELETE CASCADE,
    variant_id    BIGINT REFERENCES product_variants(id) ON DELETE CASCADE,
    CHECK (num_nonnulls(category_id, brand_id, product_id, variant_id) = 1)
);
CREATE INDEX idx_offer_targets_offer ON offer_targets (offer_id);

CREATE TABLE carts (
    id                BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id         UUID NOT NULL DEFAULT gen_random_uuid() UNIQUE,
    user_id           BIGINT REFERENCES users(id) ON DELETE CASCADE,
    guest_token       VARCHAR(64) UNIQUE,                          -- guest carts
    status            TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','merged','converted','abandoned')),
    coupon_id         BIGINT REFERENCES coupons(id) ON DELETE SET NULL,
    merged_into_id    BIGINT REFERENCES carts(id) ON DELETE SET NULL,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (user_id IS NOT NULL OR guest_token IS NOT NULL)
);
CREATE UNIQUE INDEX uq_carts_one_active_per_user ON carts (user_id) WHERE status = 'active' AND user_id IS NOT NULL;

CREATE TABLE cart_items (
    id                    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    cart_id               BIGINT NOT NULL REFERENCES carts(id) ON DELETE CASCADE,
    variant_id            BIGINT NOT NULL REFERENCES product_variants(id) ON DELETE CASCADE,
    quantity              INTEGER NOT NULL CHECK (quantity > 0),
    price_at_add          NUMERIC(12,2) NOT NULL,                  -- to flag price changes in the UI
    created_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (cart_id, variant_id)
);

CREATE TABLE wishlist_items (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id      BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    product_id   BIGINT NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    variant_id   BIGINT REFERENCES product_variants(id) ON DELETE CASCADE,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX uq_wishlist ON wishlist_items (user_id, product_id, COALESCE(variant_id, 0));

-- =====================================================================
-- MODULE 4: CHECKOUT, PAYMENTS, ORDERS, RETURNS
-- =====================================================================

CREATE TABLE shipping_methods (
    id                BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code              VARCHAR(30) NOT NULL UNIQUE,                 -- standard / express
    name              VARCHAR(100) NOT NULL,
    base_fee          NUMERIC(10,2) NOT NULL DEFAULT 0,
    free_above        NUMERIC(12,2),                               -- free shipping threshold
    est_days_min      SMALLINT,
    est_days_max      SMALLINT,
    is_active         BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE serviceable_pincodes (
    postal_code          VARCHAR(10) PRIMARY KEY,
    city                 VARCHAR(100),
    state_code           CHAR(2),
    is_serviceable       BOOLEAN NOT NULL DEFAULT TRUE,
    cod_available        BOOLEAN NOT NULL DEFAULT TRUE,
    extra_days           SMALLINT NOT NULL DEFAULT 0
);

CREATE TABLE orders (
    id                      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id               UUID NOT NULL DEFAULT gen_random_uuid() UNIQUE,
    order_number            VARCHAR(20) NOT NULL UNIQUE
                            DEFAULT ('SLK' || to_char(now(),'YYMM') || lpad(nextval('order_number_seq')::text, 8, '0')),
    user_id                 BIGINT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    cart_id                 BIGINT REFERENCES carts(id) ON DELETE SET NULL,
    idempotency_key         VARCHAR(80) NOT NULL,                  -- prevents duplicate order on retry
    status                  TEXT NOT NULL DEFAULT 'pending_payment' CHECK (status IN (
                                'pending_payment','confirmed','processing','partially_shipped','shipped',
                                'out_for_delivery','delivered','cancelled','return_in_progress','returned','completed')),
    payment_status          TEXT NOT NULL DEFAULT 'pending' CHECK (payment_status IN (
                                'pending','paid','failed','cod_pending','refund_pending','partially_refunded','refunded')),
    payment_method          TEXT CHECK (payment_method IN ('upi','card','wallet','netbanking','cod')),
    currency                CHAR(3) NOT NULL DEFAULT 'INR',
    -- money (prices GST-inclusive)
    items_total             NUMERIC(12,2) NOT NULL CHECK (items_total >= 0),     -- sum of line totals before discount
    discount_total          NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (discount_total >= 0),
    shipping_fee            NUMERIC(12,2) NOT NULL DEFAULT 0,
    cod_fee                 NUMERIC(12,2) NOT NULL DEFAULT 0,
    taxable_total           NUMERIC(12,2) NOT NULL DEFAULT 0,
    cgst_total              NUMERIC(12,2) NOT NULL DEFAULT 0,
    sgst_total              NUMERIC(12,2) NOT NULL DEFAULT 0,
    igst_total              NUMERIC(12,2) NOT NULL DEFAULT 0,
    round_off               NUMERIC(5,2)  NOT NULL DEFAULT 0,
    grand_total             NUMERIC(12,2) NOT NULL CHECK (grand_total >= 0),
    -- promo snapshot
    coupon_id               BIGINT REFERENCES coupons(id) ON DELETE SET NULL,
    coupon_code             VARCHAR(50),
    -- address snapshots (immutable copy) + origin link
    shipping_address_id     BIGINT REFERENCES addresses(id) ON DELETE SET NULL,
    shipping_address        JSONB NOT NULL,
    billing_address         JSONB NOT NULL,
    place_of_supply_state   CHAR(2) NOT NULL,
    delivery_instructions   TEXT,
    shipping_method_id      BIGINT REFERENCES shipping_methods(id) ON DELETE SET NULL,
    shipping_method_name    VARCHAR(100),
    customer_email          CITEXT,
    customer_phone          VARCHAR(15),
    placed_from             TEXT CHECK (placed_from IN ('web','android','ios','admin')),
    placed_at               TIMESTAMPTZ,
    paid_at                 TIMESTAMPTZ,
    cancelled_at            TIMESTAMPTZ,
    cancel_reason           TEXT,
    cancelled_by            BIGINT REFERENCES users(id) ON DELETE SET NULL,
    delivered_at            TIMESTAMPTZ,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (user_id, idempotency_key)
);
CREATE INDEX idx_orders_user ON orders (user_id, created_at DESC);
CREATE INDEX idx_orders_status ON orders (status, created_at DESC);
CREATE INDEX idx_orders_payment_status ON orders (payment_status);

CREATE TABLE order_items (
    id                BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id          BIGINT NOT NULL REFERENCES orders(id) ON DELETE RESTRICT,
    seller_id         BIGINT NOT NULL REFERENCES sellers(id) ON DELETE RESTRICT,
    product_id        BIGINT REFERENCES products(id) ON DELETE SET NULL,
    variant_id        BIGINT REFERENCES product_variants(id) ON DELETE SET NULL,
    -- snapshots
    sku               VARCHAR(64) NOT NULL,
    product_name      VARCHAR(255) NOT NULL,
    variant_name      VARCHAR(255),
    image_url         TEXT,
    hsn_code          VARCHAR(8),
    quantity          INTEGER NOT NULL CHECK (quantity > 0),
    mrp               NUMERIC(12,2) NOT NULL,
    unit_price        NUMERIC(12,2) NOT NULL,                      -- GST-inclusive, after offers
    discount_amount   NUMERIC(12,2) NOT NULL DEFAULT 0,            -- coupon share allocated to this line
    taxable_value     NUMERIC(12,2) NOT NULL,
    gst_rate          NUMERIC(5,2) NOT NULL,
    cgst_amount       NUMERIC(12,2) NOT NULL DEFAULT 0,
    sgst_amount       NUMERIC(12,2) NOT NULL DEFAULT 0,
    igst_amount       NUMERIC(12,2) NOT NULL DEFAULT 0,
    line_total        NUMERIC(12,2) NOT NULL,                      -- unit_price*qty - discount_amount
    status            TEXT NOT NULL DEFAULT 'pending' CHECK (status IN (
                          'pending','confirmed','packed','shipped','delivered','cancelled',
                          'return_requested','returned','refunded')),
    qty_cancelled     INTEGER NOT NULL DEFAULT 0 CHECK (qty_cancelled >= 0),
    qty_returned      INTEGER NOT NULL DEFAULT 0 CHECK (qty_returned >= 0),
    is_returnable     BOOLEAN NOT NULL DEFAULT TRUE,
    return_window_ends TIMESTAMPTZ,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (qty_cancelled + qty_returned <= quantity)
);
CREATE INDEX idx_order_items_order ON order_items (order_id);
CREATE INDEX idx_order_items_seller ON order_items (seller_id, status);
CREATE INDEX idx_order_items_variant ON order_items (variant_id);

ALTER TABLE reviews ADD CONSTRAINT fk_reviews_order_item
    FOREIGN KEY (order_item_id) REFERENCES order_items(id) ON DELETE SET NULL;

-- Tracking timeline (order-level when order_item_id IS NULL)
CREATE TABLE order_status_history (
    id               BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id         BIGINT NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    order_item_id    BIGINT REFERENCES order_items(id) ON DELETE CASCADE,
    from_status      VARCHAR(30),
    to_status        VARCHAR(30) NOT NULL,
    note             TEXT,
    changed_by       BIGINT REFERENCES users(id) ON DELETE SET NULL,
    changed_by_role  TEXT CHECK (changed_by_role IN ('customer','seller','staff','admin','system')),
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_osh_order ON order_status_history (order_id, created_at);

-- Stock holds (reserve at checkout -> commit on payment -> release on failure/expiry)
CREATE TABLE inventory_reservations (
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    variant_id    BIGINT NOT NULL REFERENCES product_variants(id) ON DELETE CASCADE,
    order_id      BIGINT NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    quantity      INTEGER NOT NULL CHECK (quantity > 0),
    status        TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','committed','released','expired')),
    expires_at    TIMESTAMPTZ NOT NULL,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_reservations_expiry ON inventory_reservations (expires_at) WHERE status = 'active';
CREATE INDEX idx_reservations_order ON inventory_reservations (order_id);

CREATE TABLE payments (
    id                    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id             UUID NOT NULL DEFAULT gen_random_uuid() UNIQUE,
    order_id              BIGINT NOT NULL REFERENCES orders(id) ON DELETE RESTRICT,
    method                TEXT NOT NULL CHECK (method IN ('upi','card','wallet','netbanking','cod')),
    provider              VARCHAR(30) NOT NULL,                    -- razorpay / cashfree / cod
    provider_order_id     VARCHAR(100),
    provider_payment_id   VARCHAR(100),
    amount                NUMERIC(12,2) NOT NULL CHECK (amount >= 0),
    currency              CHAR(3) NOT NULL DEFAULT 'INR',
    status                TEXT NOT NULL DEFAULT 'created' CHECK (status IN (
                              'created','pending','authorized','captured','failed','cancelled','refunded','partially_refunded')),
    failure_code          VARCHAR(80),
    failure_reason        TEXT,
    idempotency_key       VARCHAR(80) UNIQUE,
    raw_response          JSONB,
    initiated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    captured_at           TIMESTAMPTZ,
    created_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at            TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_payments_order ON payments (order_id);
CREATE UNIQUE INDEX uq_payments_provider_payment ON payments (provider, provider_payment_id) WHERE provider_payment_id IS NOT NULL;
CREATE INDEX idx_payments_provider_order ON payments (provider, provider_order_id);

-- Dedupes duplicate webhooks/callbacks
CREATE TABLE payment_webhook_events (
    id                BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    provider          VARCHAR(30) NOT NULL,
    event_id          VARCHAR(120) NOT NULL,
    event_type        VARCHAR(80) NOT NULL,
    payload           JSONB NOT NULL,
    signature_valid   BOOLEAN NOT NULL,
    processing_status TEXT NOT NULL DEFAULT 'received' CHECK (processing_status IN ('received','processed','ignored','failed')),
    error_message     TEXT,
    received_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    processed_at      TIMESTAMPTZ,
    UNIQUE (provider, event_id)
);

CREATE TABLE return_requests (
    id                BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id         UUID NOT NULL DEFAULT gen_random_uuid() UNIQUE,
    return_number     VARCHAR(20) NOT NULL UNIQUE,
    order_id          BIGINT NOT NULL REFERENCES orders(id) ON DELETE RESTRICT,
    user_id           BIGINT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    request_type      TEXT NOT NULL DEFAULT 'return' CHECK (request_type IN ('return','replacement')),
    status            TEXT NOT NULL DEFAULT 'requested' CHECK (status IN (
                          'requested','approved','rejected','pickup_scheduled','picked_up',
                          'received','refund_initiated','refunded','closed')),
    reason_code       VARCHAR(40) NOT NULL,                        -- damaged / wrong_item / size_issue ...
    description       TEXT,
    refund_method     TEXT CHECK (refund_method IN ('original','wallet','bank_transfer')),
    reviewed_by       BIGINT REFERENCES users(id) ON DELETE SET NULL,
    reviewed_at       TIMESTAMPTZ,
    admin_note        TEXT,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_returns_order ON return_requests (order_id);
CREATE INDEX idx_returns_status ON return_requests (status, created_at DESC);

CREATE TABLE return_request_items (
    id                   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    return_request_id    BIGINT NOT NULL REFERENCES return_requests(id) ON DELETE CASCADE,
    order_item_id        BIGINT NOT NULL REFERENCES order_items(id) ON DELETE RESTRICT,
    quantity             INTEGER NOT NULL CHECK (quantity > 0),
    item_condition       TEXT CHECK (item_condition IN ('unopened','used','damaged','defective')),
    restock              BOOLEAN,                                  -- decided on inspection
    UNIQUE (return_request_id, order_item_id)
);

CREATE TABLE return_request_media (
    id                   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    return_request_id    BIGINT NOT NULL REFERENCES return_requests(id) ON DELETE CASCADE,
    url                  TEXT NOT NULL
);

CREATE TABLE refunds (
    id                   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id            UUID NOT NULL DEFAULT gen_random_uuid() UNIQUE,
    order_id             BIGINT NOT NULL REFERENCES orders(id) ON DELETE RESTRICT,
    payment_id           BIGINT REFERENCES payments(id) ON DELETE RESTRICT,
    return_request_id    BIGINT REFERENCES return_requests(id) ON DELETE SET NULL,
    amount               NUMERIC(12,2) NOT NULL CHECK (amount > 0),
    reason               TEXT NOT NULL CHECK (reason IN ('cancellation','return','payment_failure_excess','goodwill')),
    status               TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','processing','completed','failed')),
    provider_refund_id   VARCHAR(100) UNIQUE,
    idempotency_key      VARCHAR(80) UNIQUE,
    failure_reason       TEXT,
    initiated_by         BIGINT REFERENCES users(id) ON DELETE SET NULL,
    created_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    completed_at         TIMESTAMPTZ,
    updated_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_refunds_order ON refunds (order_id);

CREATE TABLE coupon_redemptions (
    id               BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    coupon_id        BIGINT NOT NULL REFERENCES coupons(id) ON DELETE RESTRICT,
    user_id          BIGINT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    order_id         BIGINT NOT NULL REFERENCES orders(id) ON DELETE RESTRICT,
    discount_amount  NUMERIC(12,2) NOT NULL,
    status           TEXT NOT NULL DEFAULT 'applied' CHECK (status IN ('applied','reverted')),   -- reverted on cancel/payment failure
    redeemed_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (coupon_id, order_id)
);
CREATE INDEX idx_redemptions_user ON coupon_redemptions (coupon_id, user_id);

CREATE TABLE shipments (
    id                BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id         UUID NOT NULL DEFAULT gen_random_uuid() UNIQUE,
    order_id          BIGINT NOT NULL REFERENCES orders(id) ON DELETE RESTRICT,
    seller_id         BIGINT NOT NULL REFERENCES sellers(id) ON DELETE RESTRICT,
    carrier           VARCHAR(80),
    tracking_number   VARCHAR(100),
    tracking_url      TEXT,
    status            TEXT NOT NULL DEFAULT 'created' CHECK (status IN (
                          'created','packed','shipped','in_transit','out_for_delivery','delivered','failed_delivery','rto')),
    shipped_at        TIMESTAMPTZ,
    delivered_at      TIMESTAMPTZ,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_shipments_order ON shipments (order_id);
CREATE INDEX idx_shipments_tracking ON shipments (tracking_number);

CREATE TABLE shipment_items (
    shipment_id     BIGINT NOT NULL REFERENCES shipments(id) ON DELETE CASCADE,
    order_item_id   BIGINT NOT NULL REFERENCES order_items(id) ON DELETE RESTRICT,
    quantity        INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (shipment_id, order_item_id)
);

CREATE TABLE shipment_events (
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    shipment_id   BIGINT NOT NULL REFERENCES shipments(id) ON DELETE CASCADE,
    status        VARCHAR(30) NOT NULL,
    location      VARCHAR(150),
    description   TEXT,
    occurred_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_shipment_events ON shipment_events (shipment_id, occurred_at);

-- GST tax invoice (one per seller per order)
CREATE TABLE invoices (
    id                BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    invoice_number    VARCHAR(30) NOT NULL UNIQUE
                      DEFAULT ('INV' || to_char(now(),'YYMM') || lpad(nextval('invoice_number_seq')::text, 8, '0')),
    order_id          BIGINT NOT NULL REFERENCES orders(id) ON DELETE RESTRICT,
    seller_id         BIGINT NOT NULL REFERENCES sellers(id) ON DELETE RESTRICT,
    invoice_type      TEXT NOT NULL DEFAULT 'tax_invoice' CHECK (invoice_type IN ('tax_invoice','credit_note')),
    taxable_value     NUMERIC(12,2) NOT NULL,
    cgst_amount       NUMERIC(12,2) NOT NULL DEFAULT 0,
    sgst_amount       NUMERIC(12,2) NOT NULL DEFAULT 0,
    igst_amount       NUMERIC(12,2) NOT NULL DEFAULT 0,
    total_amount      NUMERIC(12,2) NOT NULL,
    pdf_url           TEXT,
    issued_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_invoices_order ON invoices (order_id);

-- =====================================================================
-- MODULE 5: ADMIN / SELLER OPERATIONS
-- =====================================================================

CREATE TABLE bulk_import_jobs (
    id               BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    seller_id        BIGINT REFERENCES sellers(id) ON DELETE CASCADE,
    created_by       BIGINT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    job_type         TEXT NOT NULL CHECK (job_type IN ('product_import','inventory_update','price_update')),
    file_url         TEXT NOT NULL,
    status           TEXT NOT NULL DEFAULT 'queued' CHECK (status IN ('queued','processing','completed','failed')),
    total_rows       INTEGER NOT NULL DEFAULT 0,
    success_rows     INTEGER NOT NULL DEFAULT 0,
    error_rows       INTEGER NOT NULL DEFAULT 0,
    error_report_url TEXT,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at      TIMESTAMPTZ
);

CREATE TABLE audit_logs (
    id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    actor_user_id  BIGINT REFERENCES users(id) ON DELETE SET NULL,
    actor_role     VARCHAR(20),
    action         VARCHAR(80) NOT NULL,                           -- 'product.update', 'order.status_change'
    entity_type    VARCHAR(50) NOT NULL,
    entity_id      BIGINT,
    before_data    JSONB,
    after_data     JSONB,
    ip_address     INET,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_audit_entity ON audit_logs (entity_type, entity_id, created_at DESC);
CREATE INDEX idx_audit_actor ON audit_logs (actor_user_id, created_at DESC);

-- =====================================================================
-- MODULE 6: MOBILE / NOTIFICATIONS / DA SYNC
-- =====================================================================

CREATE TABLE device_tokens (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id      BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    platform     TEXT NOT NULL CHECK (platform IN ('android','ios','web')),
    token        VARCHAR(512) NOT NULL UNIQUE,
    is_active    BOOLEAN NOT NULL DEFAULT TRUE,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_device_tokens_user ON device_tokens (user_id) WHERE is_active;

CREATE TABLE notifications (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id      BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    type         VARCHAR(50) NOT NULL,                             -- order_placed, order_shipped, refund_done ...
    channel      TEXT NOT NULL CHECK (channel IN ('in_app','push','email','sms')),
    title        VARCHAR(200) NOT NULL,
    body         TEXT NOT NULL,
    data         JSONB NOT NULL DEFAULT '{}'::jsonb,               -- deep-link payload (order id, etc.)
    status       TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','sent','failed')),
    sent_at      TIMESTAMPTZ,
    read_at      TIMESTAMPTZ,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_notifications_user ON notifications (user_id, created_at DESC);

CREATE TABLE notification_preferences (
    user_id      BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    type         VARCHAR(50) NOT NULL,
    channel      TEXT NOT NULL CHECK (channel IN ('in_app','push','email','sms')),
    is_enabled   BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (user_id, type, channel)
);

-- Transactional outbox: domain events for notifications + Data Analytics pipelines
CREATE TABLE event_outbox (
    id               BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_id         UUID NOT NULL DEFAULT gen_random_uuid() UNIQUE,
    aggregate_type   VARCHAR(40) NOT NULL,                         -- order, payment, user, inventory
    aggregate_id     BIGINT NOT NULL,
    event_type       VARCHAR(80) NOT NULL,                         -- order.placed, payment.captured ...
    payload          JSONB NOT NULL,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at     TIMESTAMPTZ
);
CREATE INDEX idx_outbox_unpublished ON event_outbox (id) WHERE published_at IS NULL;

-- =====================================================================
-- updated_at trigger on every table that has the column
-- =====================================================================
CREATE OR REPLACE FUNCTION set_updated_at() RETURNS trigger AS $$
BEGIN NEW.updated_at = now(); RETURN NEW; END;
$$ LANGUAGE plpgsql;

DO $$
DECLARE t RECORD;
BEGIN
  FOR t IN SELECT DISTINCT table_name FROM information_schema.columns
           WHERE table_schema = 'public' AND column_name = 'updated_at' LOOP
    EXECUTE format('CREATE TRIGGER trg_%I_updated_at BEFORE UPDATE ON %I
                    FOR EACH ROW EXECUTE FUNCTION set_updated_at()', t.table_name, t.table_name);
  END LOOP;
END $$;

-- =====================================================================
-- SEED: platform seller (single-store mode) + default shipping methods
-- =====================================================================
INSERT INTO sellers (business_name, display_name, slug, is_platform_owned, status)
VALUES ('SLICKO', 'SLICKO', 'slicko', TRUE, 'active');

INSERT INTO shipping_methods (code, name, base_fee, free_above, est_days_min, est_days_max)
VALUES ('standard', 'Standard Delivery', 49, 499, 3, 7),
       ('express',  'Express Delivery', 99, NULL, 1, 3);

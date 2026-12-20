# Loomora — Fashion Store (zLens demo website)

Loomora is a fashion e-commerce website built with Python, FastAPI and PostgreSQL. It is the first of three demo websites for the **zLens** behavioural analytics platform. Visitors can browse, use offers and coupons, and complete a simulated checkout. The site sends privacy-safe behavioural events to zLens.

## Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.12+, FastAPI, SQLAlchemy 2, Pydantic 2, Alembic |
| Database | PostgreSQL (local or Supabase) |
| Frontend | Jinja2 templates, HTML, CSS, HTMX, small vanilla JS, Lucide icons |
| Other | Passlib (PBKDF2 password hashing), Pillow (image uploads), HTTPX + pytest (tests) |

## Features

- **Catalogue:** 48 products across Women, Men, Kids, Footwear and Accessories, tagged Ethnic, Western or Casual. Each product has sizes, colours and stock, and an image set for every colour.
- **Search and browse:** live search suggestions, category pages, filters (category, price, size, colour), sorting (popularity, newest, price, discount, rating) and pagination.
- **Product pages:** a colour switch that changes the gallery, size buttons that disable out-of-stock sizes, a quantity stepper, reviews and related products.
- **Promotions from the database:** hero, offer-strip, seasonal and category banners with schedules and active flags. Clicks go through `/promo/{id}`, which counts the click and records the campaign.
- **Offer types:** collections, automatic extra % off (with countdown), and Buy 2 Get 1 Free applied in the bag.
- **Coupon engine:** checks code, active flag, dates, usage limit, first-order rule, minimum value, and category or product eligibility. It records every apply and failure, and usage per order.
- **Bag and checkout:** guest shopping, quantity updates, free-delivery progress, and a full price breakdown. Checkout is simulated (no card or UPI details are collected), stock is locked at order time, and a confirmation page follows.
- **Accounts:** register, sign in, profile and saved address, order history, and a wishlist. A guest's bag and wishlist merge into the account on sign-in.
- **Shop by vibe (machine learning):** festive, office, weekend, party, summer and winter edits on the home page, ranked by TF-IDF text similarity between the vibe and each product's name, description, category and tags.
- **Complete the look (machine learning):** on each product page, matching pieces from other garment types, scored by content similarity, items bought together in past orders, shoppers' history and popularity.
- **Admin (`/admin`):** products, variants and stock, image upload, categories, banners, promotions, coupons, orders (cancelling restores stock), inventory, and promotion performance (views, clicks, CTR, attributed orders and revenue, coupon success rate).

## Project structure

```text
Loomora/
├── app/
│   ├── main.py              FastAPI app, sessions, error pages
│   ├── config.py            Settings from .env
│   ├── database.py          Engine, session, Base
│   ├── seed.py              Demo data loader (python -m app.seed)
│   ├── seed_data.py         Categories and products
│   ├── models/              SQLAlchemy models (one file per area)
│   ├── schemas/forms.py     Pydantic validation for every form
│   ├── services/            Business logic (cart, coupons, promotions, orders, products, auth, images, art)
│   ├── routers/             Routes (pages, products, categories, promotions, cart, coupons, checkout, auth, account, admin, images)
│   ├── utils/               Rendering helpers, security, privacy
│   ├── templates/           Jinja2 templates (storefront, account, admin)
│   └── static/              CSS, JS (app.js, zlens.js, htmx), images, uploads
├── migrations/              Alembic migrations
├── tests/                   pytest suite
├── alembic.ini
├── requirements.txt
└── .env.example
```

## Database

19 tables: `users`, `categories`, `products`, `product_images`, `product_variants`, `carts`, `cart_items`, `wishlists`, `wishlist_items`, `coupons`, `coupon_products`, `coupon_usage`, `promotions`, `promotion_products`, `promotional_banners`, `orders`, `order_items`, `product_reviews`, `alembic_version`.

- A product has many variants (size + colour + SKU + stock) and many images. Each image is linked to a colour.
- A cart or wishlist belongs to a user or to a guest session key.
- An order stores a snapshot of each item (name, size, colour, SKU, image, prices), so past orders never change.
- Every table has primary keys, foreign keys, indexes on lookup columns, and `created_at` / `updated_at` timestamps.

## Run it (Windows PowerShell)

Requirements: Python 3.12 or newer and PostgreSQL 16 or newer. Copy `.env.example` to `.env` and set `DATABASE_URL`, for example `postgresql://postgres:<password>@localhost:5432/loomora`.

```powershell
pip install -r requirements.txt
python -m alembic upgrade head
python -m app.seed
python -m uvicorn app.main:app --port 8001
```

Open http://127.0.0.1:8001.

### Supabase

In Supabase, go to **Connect** and copy the **Session pooler** URI (port 5432, works over IPv4). Use it as `DATABASE_URL`:

```
DATABASE_URL=postgresql://postgres.PROJECT_REF:PASSWORD@aws-0-REGION.pooler.supabase.com:5432/postgres?sslmode=require
```

The app accepts `postgres://`, `postgresql://` or `postgresql+psycopg://`. Prepared statements are turned off, so the transaction pooler (port 6543) also works.

## Environment variables

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | PostgreSQL connection string |
| `SECRET_KEY` | Signs session cookies. Use a long random value. |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | Admin account created by the seed (only when it doesn't exist yet) |
| `ZLENS_SCRIPT_URL` | URL of the zLens tracker, e.g. `https://your-zlens-domain/z.js` |
| `ZLENS_SITE_ID` | This website's zLens site ID |
| `ZLENS_DEBUG` | `true` logs every event to the browser console |
| `HTTPS_ONLY_COOKIES` | `true` in production |

## zLens integration

The tracker loads only when `ZLENS_SCRIPT_URL` and `ZLENS_SITE_ID` are set **and** the visitor accepts the analytics banner. It is injected as:

```html
<script src="ZLENS_SCRIPT_URL" data-site-id="ZLENS_SITE_ID" defer></script>
```

`app/static/js/zlens.js` wraps every event and calls `zLens.track(name, props)` once the tracker is ready. Events raised before consent wait in a queue. If the visitor declines, events are dropped.

Every event carries `anonymous_id`, `session_id`, `page_type`, `page_path`, `store` and `ts`. Product, cart, checkout and purchase events also carry `attributed_campaign` / `attributed_banner_id` after a banner click, and `after_promotion` after a promotion page view.

| Group | Events |
|---|---|
| Visitor | `page_view`, `session_start`, `session_end`, `search_performed`, `category_selected`, `product_view`, `product_image_view`, `filter_applied`, `sort_applied` |
| Shopping | `add_to_cart`, `remove_from_cart`, `cart_viewed`, `quantity_updated`, `wishlist_added`, `wishlist_removed`, `checkout_started`, `purchase_completed` |
| Promotions | `banner_viewed`, `banner_clicked`, `promotion_viewed`, `promotion_clicked`, `coupon_viewed`, `coupon_applied`, `coupon_failed` (with `reason`), `coupon_removed`, `coupon_copied` |

**Privacy:**

- No name, email, phone, address, password, payment detail, user ID or order number is ever sent.
- Search terms are lower-cased, capped at 60 characters, and redacted if they look like an email or phone number.
- Coupon codes that aren't valid code formats are sent as `[invalid_format]`.
- The browser wrapper also strips any personal-data keys and email or phone-like values before sending.

**Notes:**

- A session ends after 30 minutes of inactivity. `session_end` is sent when the visitor's next session starts.
- Cart abandonment = sessions with `add_to_cart` or `checkout_started` but no `purchase_completed`.
- Banner CTR = `banner_clicked` / `banner_viewed` per `banner_id`.

## Demo coupons

| Code | Rule |
|---|---|
| `WELCOME10` | 10% off the first order (checked again by email at checkout) |
| `STYLE20` | 20% off when eligible items total ₹1,999 or more |
| `ETHNIC15` | 15% off Ethnic Wear items only |
| `FESTIVE25` | 25% off 8 selected festive products |
| `MONSOON30` | Expired, for testing the failure path |

Offers are seeded relative to the current date. Run `python -m app.seed --refresh-offers` (or the last notebook cell) before a demo to restart every offer window.

## Tests

```bash
pytest -q
```

Tests use a temporary SQLite database by default. To run them on PostgreSQL, set `TEST_DATABASE_URL` to an empty database. The tests cover:

- registration and login
- search, filters and sorting
- cart operations and guest merge
- every coupon rule and discount calculation
- Buy 2 Get 1
- banner navigation and campaign attribution
- order creation, totals and stock
- admin access and cancellation
- zLens events and privacy

## Deploy on Vercel

1. Create a free PostgreSQL database on Neon or Supabase and copy its connection string (for Supabase use the **Session pooler** string).
2. From this folder, create the tables and demo data in that database:

```powershell
$env:DATABASE_URL="<cloud connection string>"; python -m alembic upgrade head; python -m app.seed; Remove-Item Env:DATABASE_URL
```

3. Push the folder to GitHub. In Vercel choose **Add New**, then **Project**, and import the repository. Vercel finds the FastAPI app in `app/main.py`.
4. Add the environment variables `DATABASE_URL`, `SECRET_KEY`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `HTTPS_ONLY_COOKIES=true`, `ZLENS_SCRIPT_URL` and `ZLENS_SITE_ID`, then deploy.

Images uploaded from the admin panel are not kept on Vercel, because its file system is read-only; the catalogue images that come with the demo data work normally.

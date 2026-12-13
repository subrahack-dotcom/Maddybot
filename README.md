# Maddy X Store

Telegram storefront based on the supplied Panel Army feature set, rebranded as Maddy X Store and using PanelPay for all new UPI payments. Built with Python, aiogram and PostgreSQL.

## Railway environment variables

Required:
- `BOT_TOKEN` — Telegram shop bot token
- `ADMIN_IDS` — comma-separated numeric Telegram admin IDs
- `DATABASE_URL` — PostgreSQL connection string
- `PANELPAY_API_KEY` — API key generated from your PanelPay account
- `PANELPAY_API_URL` — default `https://panlpe-production.up.railway.app`
- `PUBLIC_BASE_URL` — public HTTPS Railway domain, without a trailing slash
- `ADMINSHOPS_API_TOKEN` — required for API-backed plans and catalog fetching

Optional:
- `ADMIN_NOTIFICATION_BOT_TOKEN` — separate send-only admin notification bot
- `CENTRAL_MANAGER_API_KEY` — shared secret for the Central Manager website
- `DB_SSL` (default `require`) and `DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `DB_POOL_TIMEOUT`, `DB_POOL_RECYCLE`

## Payment flow

Product purchases, reseller reactivation top-ups and wallet deposits use PanelPay dynamic UPI orders. The bot creates an order through PanelPay, builds a QR from the returned UPI link, and verifies payment by calling PanelPay's order-status endpoint. A payment is fulfilled only after the provider reports `paid` and the returned order ID and exact INR amount match the local order. The database stores the PanelPay order ID with a unique index, and fulfillment/wallet-credit functions use row locks and unique transaction references to prevent duplicate delivery or credit.

PanelPay API base URL: `https://panlpe-production.up.railway.app`
Order creation: `POST /api/public/v1/orders`
Order verification: `GET /api/public/v1/orders/{order_id}`

No FamGateway webhook is required. This build uses server-to-server PanelPay order-status verification and startup recovery for pending orders. Existing legacy FamGateway order IDs/records are retained as history only; new orders use PanelPay.

## Deploy

1. Upload the contents of this project to Railway.
2. Set the environment variables above.
3. Keep the PostgreSQL database and do not reset it. Startup migrations are additive and preserve existing data.
4. Deploy, then test one small product purchase and one wallet top-up. Confirm the correct receiving account gets the funds and that each order is fulfilled once.

Live provider transactions and Railway deployment cannot be tested from this build environment. Never share your API key, bot token or database URL.

## Features

This build retains the supplied Panel Army project feature set, including game/category/product/plan catalog, local stock and key management, user/seller/reseller roles, role-based prices, wallet, referral rewards, coupons, broadcast tools, admin dashboards and logs, order/refund/payment reconciliation, AdminShops API-backed products and Guild Glory flows, and the separate Central Manager dashboard/backend. Customer-facing branding is Maddy X Store.

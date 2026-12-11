MADDY X SHOP BOT - CENTRAL MANAGER READY COPY

This is a separate copy of the supplied Panel Army bot source.
The original Panel Army bot and the existing Central Manager project are not modified.

BOT IDENTITY
- Display name: Maddy X Shop Bot
- Username default: MaddyX_panel_dealer
- Admin contact default: @MaddyX_panel_dealer

SHOP FLOW
Shop Now -> Category -> Product -> Plan
There is no game-selection step in this copy.

RAILWAY DEPLOYMENT
1. Deploy this folder as a NEW Railway service.
2. Set BOT_TOKEN to the token created for Maddy X Shop Bot in BotFather.
3. Set ADMIN_ID to your friend's numeric Telegram user ID.
4. Set ADMIN_CONTACT=@MaddyX_panel_dealer.
5. Set BOT_USERNAME=MaddyX_panel_dealer.
6. Set CENTRAL_MANAGER_API_KEY to a unique random secret (at least 32 characters).
7. Attach a Railway Volume and set DATABASE_PATH to a file on that volume, e.g. /app/data/Cuibcc.db.
8. Keep Railway's generated HTTPS domain and PORT variable enabled.

CONNECT TO THE EXISTING CENTRAL MANAGER
After deployment, open your EXISTING Central Manager website -> Connect New Bot.
- Display name: Maddy X Shop Bot
- API URL: the Maddy Railway HTTPS base URL (no path)
- Secret API Key: exactly the same CENTRAL_MANAGER_API_KEY configured on Maddy
Then choose Verify & Connect.

CENTRAL MANAGER CAPABILITIES
- Category/product/plan listing is read from Maddy's own SQLite database.
- Rename/delete categories and products.
- Edit plan prices.
- Move products between categories (the existing manager's move dialog may ask for a Game value; Maddy ignores Game and applies the selected category).
- View/add/update/delete local key stock.
- View users and promote/downgrade Regular User and Reseller roles.

LIMITATIONS
- Supplier catalog import is disabled for Maddy because the supplied reseller API integration does not include a catalog-list endpoint.
- Maddy's database supports Regular User and Reseller only; Seller role is not implemented in this bot.
- Payment gateway credentials and reseller API credentials remain bot-specific and must be configured separately. They are not shared with Panel Army.

DATABASE
The bot creates its SQLite tables and migrations automatically at startup. No manual SQL table creation is required. Use a persistent Railway Volume so Cuibcc.db survives redeployments.

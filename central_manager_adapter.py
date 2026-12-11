"""Central Manager adapter for Maddy X Shop Bot.

This adapter exposes read/write operations against this bot's own SQLite schema.
It intentionally does not expose Telegram credentials or supplier API secrets.
"""
import hmac
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from aiohttp import web

DB_PATH = os.getenv("DATABASE_PATH", "Cuibcc.db")
API_KEY = os.getenv("CENTRAL_MANAGER_API_KEY", "")


@contextmanager
def _db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _json_error(message, status=400):
    return web.json_response({"ok": False, "error": message}, status=status)


def install_routes(app: web.Application):
    if len(API_KEY) < 32:
        raise RuntimeError("CENTRAL_MANAGER_API_KEY must be at least 32 characters")

    @web.middleware
    async def auth_middleware(request, handler):
        supplied = request.headers.get("Authorization", "")
        supplied = supplied[7:].strip() if supplied.lower().startswith("bearer ") else ""
        if not supplied or not hmac.compare_digest(API_KEY, supplied):
            return _json_error("unauthorized", 401)
        return await handler(request)

    app.middlewares.append(auth_middleware)

    async def capabilities(request):
        from main import bot
        me = await bot.get_me()
        return web.json_response({"ok": True, "data": {
            "name": "Maddy X Shop Bot", "username": me.username or "MaddyX_panel_dealer",
            "bot_id": me.id, "catalog_mode": "category_product_plan",
            "supports_catalog_import": False, "supports_seller_roles": False
        }})

    async def catalog_import_not_supported(request):
        return _json_error("This bot has no supplier catalog-list endpoint configured. Use Live Database Control to manage its existing products, plans and stock.", 501)

    async def manage_catalog(request):
        with _db() as conn:
            rows = conn.execute("""
                SELECT p.*, (SELECT COUNT(*) FROM product_keys k WHERE k.product_id=p.id AND k.is_used=0) AS available,
                       (SELECT COUNT(*) FROM product_keys k WHERE k.product_id=p.id AND k.is_used=1) AS sold
                FROM products p ORDER BY p.category, p.panel_name, p.name, p.id
            """).fetchall()
            groups = {}
            for p in rows:
                parent_name = (p["panel_name"] or p["name"] or "Unnamed Product").strip()
                key = (p["category"] or "Other Products", parent_name)
                if key not in groups:
                    groups[key] = {"id": p["id"], "name": parent_name, "game": "", "category": key[0], "listing_source": "MANUAL", "plans": []}
                groups[key]["plans"].append({
                    "id": p["id"], "duration": p["duration_string"] or p["validity"] or p["name"],
                    "pid": p["product_pid"] or "", "user_price": float(p["price_inr"] or 0),
                    "seller_price": float(p["reseller_price"] or 0), "reseller_price": float(p["reseller_price"] or 0),
                    "available": int(p["available"] or 0), "sold": int(p["sold"] or 0), "expired": 0
                })
            categories = {}
            for (cat, _), group in groups.items():
                categories[cat] = categories.get(cat, 0) + 1
            return web.json_response({"ok": True, "data": {
                "games": [], "categories": [{"game": "", "name": n, "count": count} for n, count in sorted(categories.items())],
                "products": list(groups.values())
            }})

    async def rename_category(request):
        body = await request.json()
        old, new = str(body.get("old_name", "")).strip(), str(body.get("new_name", "")).strip()
        if not old or not new: return _json_error("old_name and new_name are required")
        with _db() as conn:
            cur = conn.execute("UPDATE products SET category=? WHERE category=?", (new, old))
            return web.json_response({"ok": True, "updated": cur.rowcount})

    async def delete_category(request):
        body = await request.json()
        name = str(body.get("name", "")).strip()
        if not name: return _json_error("category name is required")
        with _db() as conn:
            ids = [r[0] for r in conn.execute("SELECT id FROM products WHERE category=?", (name,)).fetchall()]
            if ids:
                conn.executemany("DELETE FROM product_keys WHERE product_id=?", [(i,) for i in ids])
                conn.execute("DELETE FROM products WHERE category=?", (name,))
            return web.json_response({"ok": True, "deleted_products": len(ids)})

    async def rename_product(request):
        body = await request.json(); pid = int(request.match_info["product_id"])
        name = str(body.get("name", "")).strip()
        if not name: return _json_error("product name is required")
        with _db() as conn:
            row = conn.execute("SELECT category,panel_name,name FROM products WHERE id=?", (pid,)).fetchone()
            if not row: return _json_error("product not found", 404)
            if row["panel_name"]:
                conn.execute("UPDATE products SET panel_name=? WHERE category=? AND panel_name=?", (name, row["category"], row["panel_name"]))
            else:
                conn.execute("UPDATE products SET name=? WHERE id=?", (name, pid))
        return web.json_response({"ok": True})

    async def delete_product(request):
        pid = int(request.match_info["product_id"])
        with _db() as conn:
            row = conn.execute("SELECT category,panel_name,name FROM products WHERE id=?", (pid,)).fetchone()
            if not row: return _json_error("product not found", 404)
            if row["panel_name"]:
                ids = [r[0] for r in conn.execute("SELECT id FROM products WHERE category=? AND panel_name=?", (row["category"], row["panel_name"]))]
            else: ids = [pid]
            conn.executemany("DELETE FROM product_keys WHERE product_id=?", [(i,) for i in ids])
            conn.executemany("DELETE FROM products WHERE id=?", [(i,) for i in ids])
        return web.json_response({"ok": True, "deleted_plans": len(ids)})

    async def edit_plan(request):
        plan_id = int(request.match_info["plan_id"]); body = await request.json()
        try:
            user_price = float(body.get("user_price"))
            seller_price = float(body.get("seller_price", body.get("reseller_price", 0)))
            reseller_price = float(body.get("reseller_price", seller_price))
            if min(user_price, seller_price, reseller_price) < 0: raise ValueError()
        except (TypeError, ValueError): return _json_error("valid non-negative prices are required")
        with _db() as conn:
            cur = conn.execute("UPDATE products SET price_inr=?, reseller_price=? WHERE id=?", (user_price, reseller_price, plan_id))
            if not cur.rowcount: return _json_error("plan not found", 404)
        return web.json_response({"ok": True})

    async def move_products(request):
        body = await request.json(); ids = body.get("product_ids") or []; category = str(body.get("category", "")).strip()
        if not isinstance(ids, list) or not ids or not category: return _json_error("product_ids and category are required")
        moved = 0
        with _db() as conn:
            for pid in ids:
                row = conn.execute("SELECT category,panel_name FROM products WHERE id=?", (int(pid),)).fetchone()
                if not row: continue
                if row["panel_name"]:
                    cur = conn.execute("UPDATE products SET category=? WHERE category=? AND panel_name=?", (category, row["category"], row["panel_name"]))
                else: cur = conn.execute("UPDATE products SET category=? WHERE id=?", (category, int(pid)))
                moved += cur.rowcount
        return web.json_response({"ok": True, "moved_plan_rows": moved})

    async def inventory(request):
        with _db() as conn:
            rows = conn.execute("""
                SELECT k.id,k.product_id,k.key_text,k.is_used,p.name,p.panel_name,p.category,p.duration_string,p.validity,p.product_pid
                FROM product_keys k LEFT JOIN products p ON p.id=k.product_id ORDER BY k.id DESC LIMIT 2000
            """).fetchall()
            items = [{"key_id": r["id"], "plan_id": r["product_id"], "product_name": r["panel_name"] or r["name"] or "Unknown",
                      "duration": r["duration_string"] or r["validity"] or r["name"], "game": "", "category": r["category"] or "",
                      "pid": r["product_pid"] or "", "key_text": r["key_text"], "status": "SOLD" if r["is_used"] else "AVAILABLE"} for r in rows]
            summary = [{"status": s, "count": sum(1 for x in items if x["status"] == s)} for s in ("AVAILABLE", "SOLD", "EXPIRED")]
            return web.json_response({"ok": True, "items": items, "summary": summary})

    async def add_inventory(request):
        body = await request.json(); plan_id = body.get("plan_id"); keys = body.get("keys") or []
        if not plan_id or not isinstance(keys, list) or not keys: return _json_error("plan_id and keys are required")
        clean = list(dict.fromkeys(str(k).strip() for k in keys if str(k).strip()))
        with _db() as conn:
            if not conn.execute("SELECT 1 FROM products WHERE id=?", (int(plan_id),)).fetchone(): return _json_error("plan not found", 404)
            conn.executemany("INSERT INTO product_keys(product_id,key_text,is_used) VALUES(?,?,0)", [(int(plan_id), k) for k in clean])
            conn.execute("UPDATE products SET stock=COALESCE(stock,0)+? WHERE id=?", (len(clean), int(plan_id)))
        return web.json_response({"ok": True, "added": len(clean)})

    async def update_inventory(request):
        key_id = int(request.match_info["key_id"]); body = await request.json(); status = str(body.get("status", "")).upper()
        if status not in ("AVAILABLE", "SOLD"): return _json_error("Maddy supports AVAILABLE and SOLD key states only")
        with _db() as conn:
            row = conn.execute("SELECT product_id,is_used FROM product_keys WHERE id=?", (key_id,)).fetchone()
            if not row: return _json_error("key not found", 404)
            next_used = 1 if status == "SOLD" else 0
            if int(row["is_used"] or 0) != next_used:
                conn.execute("UPDATE product_keys SET is_used=? WHERE id=?", (next_used, key_id))
                delta = -1 if next_used else 1
                conn.execute("UPDATE products SET stock=MAX(COALESCE(stock,0)+?,0) WHERE id=?", (delta, row["product_id"]))
        return web.json_response({"ok": True})

    async def delete_inventory(request):
        key_id = int(request.match_info["key_id"])
        with _db() as conn:
            row = conn.execute("SELECT product_id,is_used FROM product_keys WHERE id=?", (key_id,)).fetchone()
            if not row: return _json_error("key not found", 404)
            conn.execute("DELETE FROM product_keys WHERE id=?", (key_id,))
            if not row["is_used"]:
                conn.execute("UPDATE products SET stock=MAX(COALESCE(stock,0)-1,0) WHERE id=?", (row["product_id"],))
        return web.json_response({"ok": True})

    async def roles(request):
        with _db() as conn:
            rows = conn.execute("SELECT user_id,first_name,username,balance,is_reseller FROM users ORDER BY user_id DESC LIMIT 500").fetchall()
            users = [{"user_id": r["user_id"], "full_name": r["first_name"] or "", "username": r["username"] or "",
                      "wallet_balance": float(r["balance"] or 0), "role": "reseller" if r["is_reseller"] else "user"} for r in rows]
            return web.json_response({"ok": True, "users": users, "supports_seller_roles": False})

    async def update_role(request):
        user_id = int(request.match_info["user_id"]); body = await request.json(); role = str(body.get("role", "")).lower()
        if role not in ("user", "reseller"): return _json_error("Maddy supports only user and reseller roles")
        with _db() as conn:
            if not conn.execute("SELECT 1 FROM users WHERE user_id=?", (user_id,)).fetchone(): return _json_error("user not found", 404)
            if role == "reseller":
                conn.execute("UPDATE users SET is_reseller=1,account_type='Reseller',reseller_since=COALESCE(reseller_since,?) WHERE user_id=?", (datetime.now().strftime("%Y-%m-%d"), user_id))
            else:
                conn.execute("UPDATE users SET is_reseller=0,account_type='Regular',reseller_since=NULL WHERE user_id=?", (user_id,))
        return web.json_response({"ok": True})

    app.router.add_get("/central-manager/capabilities", capabilities)
    app.router.add_get("/central-manager/catalog", catalog_import_not_supported)
    app.router.add_post("/central-manager/listing/preview", catalog_import_not_supported)
    app.router.add_post("/central-manager/listing/apply", catalog_import_not_supported)
    app.router.add_get("/central-manager/manage/catalog", manage_catalog)
    app.router.add_post("/central-manager/manage/category/rename", rename_category)
    app.router.add_post("/central-manager/manage/category/delete", delete_category)
    app.router.add_patch("/central-manager/manage/products/{product_id}", rename_product)
    app.router.add_delete("/central-manager/manage/products/{product_id}", delete_product)
    app.router.add_patch("/central-manager/manage/plans/{plan_id}", edit_plan)
    app.router.add_post("/central-manager/manage/products/move", move_products)
    app.router.add_get("/central-manager/manage/inventory", inventory)
    app.router.add_post("/central-manager/manage/inventory", add_inventory)
    app.router.add_patch("/central-manager/manage/inventory/{key_id}", update_inventory)
    app.router.add_delete("/central-manager/manage/inventory/{key_id}", delete_inventory)
    app.router.add_get("/central-manager/manage/roles", roles)
    app.router.add_patch("/central-manager/manage/roles/{user_id}", update_role)

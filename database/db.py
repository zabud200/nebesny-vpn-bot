import asyncpg
from datetime import datetime, timedelta
from config import DATABASE_URL

_pool = None

async def get_pool():
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(DATABASE_URL, ssl='require')
    return _pool

async def init_db():
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            telegram_id BIGINT PRIMARY KEY, username TEXT, first_name TEXT, registered_at TEXT,
            status TEXT DEFAULT 'inactive', access_until TEXT, max_devices INTEGER DEFAULT 0,
            subscription_name TEXT, subscription_start TEXT, subscription_status TEXT DEFAULT 'none',
            stars_balance INTEGER DEFAULT 0, referrer_id BIGINT DEFAULT NULL,
            referral_bonus_paid INTEGER DEFAULT 0, trial_used INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS devices (
            id SERIAL PRIMARY KEY, user_id BIGINT NOT NULL, name TEXT, type TEXT, config TEXT,
            status TEXT DEFAULT 'active', created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS tickets (
            id SERIAL PRIMARY KEY, user_id BIGINT NOT NULL, category TEXT, message TEXT,
            status TEXT DEFAULT 'open', created_at TEXT, admin_reply TEXT
        );
        CREATE TABLE IF NOT EXISTS payments (
            id SERIAL PRIMARY KEY, user_id BIGINT NOT NULL, stars INTEGER, days INTEGER,
            devices INTEGER, charge_id TEXT, created_at TEXT,
            method TEXT DEFAULT 'stars'
        );
        CREATE TABLE IF NOT EXISTS promocodes (
            code TEXT PRIMARY KEY, discount INTEGER, uses_left INTEGER
        );
        """)

# ... (Функции для users, devices, tickets оставляем без изменений, чтобы не ломать)
# Я вставляю полный код файла.

async def create_user(tg_id, username, first_name, referrer_id=None):
    pool = await get_pool()
    async with pool.acquire() as conn:
        exists = await conn.fetchval("SELECT telegram_id FROM users WHERE telegram_id = $1", tg_id)
        if not exists:
            await conn.execute("INSERT INTO users (telegram_id, username, first_name, registered_at, referrer_id) VALUES ($1,$2,$3,$4,$5)", tg_id, username, first_name, datetime.now().isoformat(), referrer_id)
            return True
    return False

async def get_user(tg_id):
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT * FROM users WHERE telegram_id = $1", tg_id)
        return dict(row) if row else None

async def get_all_users():
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT * FROM users")
        return [dict(r) for r in rows]

async def grant_access(tg_id, days, max_devices, sub_name="Стандарт", is_trial=False):
    now = datetime.now()
    base = now
    u = await get_user(tg_id)
    if u and u.get("access_until") and u.get("status") == "active":
        try:
            current = datetime.fromisoformat(u["access_until"])
            if current > now: base = current
        except Exception: pass
    until = base + timedelta(days=days)
    
    pool = await get_pool()
    async with pool.acquire() as conn:
        if is_trial:
            await conn.execute("UPDATE users SET status='active', access_until=$1, max_devices=$2, subscription_name=$3, subscription_start=$4, subscription_status='active', trial_used=1 WHERE telegram_id=$5", until.isoformat(), max_devices, sub_name, now.isoformat(), tg_id)
        else:
            await conn.execute("UPDATE users SET status='active', access_until=$1, max_devices=$2, subscription_name=$3, subscription_start=$4, subscription_status='active' WHERE telegram_id=$5", until.isoformat(), max_devices, sub_name, now.isoformat(), tg_id)

async def revoke_access(tg_id):
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("UPDATE users SET status='inactive', access_until=NULL, max_devices=0, subscription_status='inactive' WHERE telegram_id=$1", tg_id)

async def set_user_status(tg_id, status):
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("UPDATE users SET status=$1 WHERE telegram_id=$2", status, tg_id)

async def add_stars(tg_id, amount):
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("UPDATE users SET stars_balance = stars_balance + $1 WHERE telegram_id=$2", amount, tg_id)

async def deduct_stars(tg_id, amount):
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("UPDATE users SET stars_balance = stars_balance - $1 WHERE telegram_id=$2", amount, tg_id)

async def mark_referral_paid(tg_id):
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("UPDATE users SET referral_bonus_paid=1 WHERE telegram_id=$1", tg_id)

async def get_devices(user_id):
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT * FROM devices WHERE user_id=$1", user_id)
        return [dict(r) for r in rows]

async def get_device(device_id):
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT * FROM devices WHERE id=$1", device_id)
        return dict(row) if row else None

async def add_device(user_id, name, dtype, config):
    pool = await get_pool()
    async with pool.acquire() as conn:
        return await conn.fetchval("INSERT INTO devices (user_id, name, type, config, created_at) VALUES ($1,$2,$3,$4,$5) RETURNING id", user_id, name, dtype, config, datetime.now().isoformat())

async def delete_device(device_id):
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM devices WHERE id=$1", device_id)

async def create_ticket(user_id, category, message):
    pool = await get_pool()
    async with pool.acquire() as conn:
        return await conn.fetchval("INSERT INTO tickets (user_id, category, message, created_at) VALUES ($1,$2,$3,$4) RETURNING id", user_id, category, message, datetime.now().isoformat())

async def get_open_tickets():
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT * FROM tickets WHERE status='open' ORDER BY id DESC")
        return [dict(r) for r in rows]

async def get_ticket(ticket_id):
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT * FROM tickets WHERE id=$1", ticket_id)
        return dict(row) if row else None

async def reply_ticket(ticket_id, reply):
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("UPDATE tickets SET admin_reply=$1, status='closed' WHERE id=$2", reply, ticket_id)

# --- ИСПРАВЛЕННАЯ СТАТИСТИКА ---
async def get_stats():
    pool = await get_pool()
    async with pool.acquire() as conn:
        stats = {}
        queries = {
            "total_users": "SELECT COUNT(*) FROM users", 
            "active": "SELECT COUNT(*) FROM users WHERE status='active'",
            "inactive": "SELECT COUNT(*) FROM users WHERE status='inactive'", 
            "blocked": "SELECT COUNT(*) FROM users WHERE status='blocked'",
            "devices": "SELECT COUNT(*) FROM devices", 
            "tickets_open": "SELECT COUNT(*) FROM tickets WHERE status='open'"
        }
        for name, q in queries.items():
            try:
                val = await conn.fetchval(q)
                stats[name] = val if val is not None else 0
            except Exception as e:
                print(f"Ошибка в запросе {name}: {e}")
                stats[name] = 0
        return stats

# --- ОПЛАТЫ ---
async def add_payment(user_id: int, stars: int, days: int, devices: int, charge_id: str, method: str = "stars"):
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("INSERT INTO payments (user_id, stars, days, devices, charge_id, created_at, method) VALUES ($1,$2,$3,$4,$5,$6,$7)", user_id, stars, days, devices, charge_id, datetime.now().isoformat(), method)

async def get_all_payments():
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT * FROM payments ORDER BY id DESC")
        return [dict(r) for r in rows]

# --- ИСПРАВЛЕННЫЙ ДОХОД ---
async def get_income_stars() -> int:
    pool = await get_pool()
    async with pool.acquire() as conn:
        try:
            total = await conn.fetchval("SELECT COALESCE(SUM(stars), 0) FROM payments WHERE method='stars'")
            return int(total or 0)
        except Exception as e:
            print(f"Ошибка при подсчете дохода: {e}")
            return 0

# --- ПРОМОКОДЫ ---
async def check_promo(code: str):
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT * FROM promocodes WHERE code = $1 AND uses_left > 0", code.upper())
        return dict(row) if row else None

async def use_promo(code: str):
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("UPDATE promocodes SET uses_left = uses_left - 1 WHERE code = $1", code.upper())

async def add_promo(code: str, discount: int, uses: int):
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("INSERT INTO promocodes (code, discount, uses_left) VALUES ($1, $2, $3) ON CONFLICT (code) DO UPDATE SET discount=$2, uses_left=$3", code.upper(), discount, uses)

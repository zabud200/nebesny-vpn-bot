import aiosqlite
from datetime import datetime, timedelta
from config import DB_PATH


async def _connect():
    db = await aiosqlite.connect(DB_PATH)
    db.row_factory = aiosqlite.Row
    return db


async def init_db():
    db = await _connect()
    await db.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        telegram_id INTEGER PRIMARY KEY,
        username TEXT,
        first_name TEXT,
        registered_at TEXT,
        status TEXT DEFAULT 'inactive',
        access_until TEXT,
        max_devices INTEGER DEFAULT 0,
        subscription_name TEXT,
        subscription_start TEXT,
        subscription_status TEXT DEFAULT 'none'
    );
    CREATE TABLE IF NOT EXISTS devices (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        name TEXT,
        type TEXT,
        config TEXT,
        status TEXT DEFAULT 'active',
        created_at TEXT
    );
    CREATE TABLE IF NOT EXISTS tickets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        category TEXT,
        message TEXT,
        status TEXT DEFAULT 'open',
        created_at TEXT,
        admin_reply TEXT
    );
    CREATE TABLE IF NOT EXISTS payments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        stars INTEGER,
        days INTEGER,
        devices INTEGER,
        charge_id TEXT,
        created_at TEXT
    );
    """)
    await db.commit()
    await db.close()


# ---------- Users ----------
async def create_user(tg_id, username, first_name):
    db = await _connect()
    await db.execute(
        "INSERT OR IGNORE INTO users (telegram_id, username, first_name, registered_at) VALUES (?,?,?,?)",
        (tg_id, username, first_name, datetime.now().isoformat())
    )
    await db.commit()
    await db.close()


async def get_user(tg_id):
    db = await _connect()
    cur = await db.execute("SELECT * FROM users WHERE telegram_id = ?", (tg_id,))
    row = await cur.fetchone()
    await db.close()
    return dict(row) if row else None


async def get_all_users():
    db = await _connect()
    cur = await db.execute("SELECT * FROM users")
    rows = await cur.fetchall()
    await db.close()
    return [dict(r) for r in rows]


async def grant_access(tg_id, days, max_devices, sub_name="Стандарт"):
    now = datetime.now()
    base = now
    u = await get_user(tg_id)
    if u and u.get("access_until") and u.get("status") == "active":
        try:
            current = datetime.fromisoformat(u["access_until"])
            if current > now:
                base = current
        except Exception:
            pass
    until = base + timedelta(days=days)
    db = await _connect()
    await db.execute(
        """UPDATE users SET status='active', access_until=?, max_devices=?,
           subscription_name=?, subscription_start=?, subscription_status='active'
           WHERE telegram_id=?""",
        (until.isoformat(), max_devices, sub_name, now.isoformat(), tg_id)
    )
    await db.commit()
    await db.close()


async def revoke_access(tg_id):
    db = await _connect()
    await db.execute(
        "UPDATE users SET status='inactive', access_until=NULL, max_devices=0, subscription_status='inactive' WHERE telegram_id=?",
        (tg_id,)
    )
    await db.commit()
    await db.close()


async def set_user_status(tg_id, status):
    db = await _connect()
    await db.execute("UPDATE users SET status=? WHERE telegram_id=?", (status, tg_id))
    await db.commit()
    await db.close()


# ---------- Devices ----------
async def get_devices(user_id):
    db = await _connect()
    cur = await db.execute("SELECT * FROM devices WHERE user_id=?", (user_id,))
    rows = await cur.fetchall()
    await db.close()
    return [dict(r) for r in rows]


async def get_device(device_id):
    db = await _connect()
    cur = await db.execute("SELECT * FROM devices WHERE id=?", (device_id,))
    row = await cur.fetchone()
    await db.close()
    return dict(row) if row else None


async def add_device(user_id, name, dtype, config):
    db = await _connect()
    cur = await db.execute(
        "INSERT INTO devices (user_id, name, type, config, created_at) VALUES (?,?,?,?,?)",
        (user_id, name, dtype, config, datetime.now().isoformat())
    )
    await db.commit()
    dev_id = cur.lastrowid
    await db.close()
    return dev_id


async def delete_device(device_id):
    db = await _connect()
    await db.execute("DELETE FROM devices WHERE id=?", (device_id,))
    await db.commit()
    await db.close()


# ---------- Tickets ----------
async def create_ticket(user_id, category, message):
    db = await _connect()
    cur = await db.execute(
        "INSERT INTO tickets (user_id, category, message, created_at) VALUES (?,?,?,?)",
        (user_id, category, message, datetime.now().isoformat())
    )
    await db.commit()
    tid = cur.lastrowid
    await db.close()
    return tid


async def get_open_tickets():
    db = await _connect()
    cur = await db.execute("SELECT * FROM tickets WHERE status='open' ORDER BY id DESC")
    rows = await cur.fetchall()
    await db.close()
    return [dict(r) for r in rows]


async def get_ticket(ticket_id):
    db = await _connect()
    cur = await db.execute("SELECT * FROM tickets WHERE id=?", (ticket_id,))
    row = await cur.fetchone()
    await db.close()
    return dict(row) if row else None


async def reply_ticket(ticket_id, reply):
    db = await _connect()
    await db.execute(
        "UPDATE tickets SET admin_reply=?, status='closed' WHERE id=?",
        (reply, ticket_id)
    )
    await db.commit()
    await db.close()


# ---------- Stats ----------
async def get_stats():
    db = await _connect()
    stats = {}
    for name, q in {
        "total_users": "SELECT COUNT(*) FROM users",
        "active": "SELECT COUNT(*) FROM users WHERE status='active'",
        "inactive": "SELECT COUNT(*) FROM users WHERE status='inactive'",
        "blocked": "SELECT COUNT(*) FROM users WHERE status='blocked'",
        "devices": "SELECT COUNT(*) FROM devices",
        "tickets_open": "SELECT COUNT(*) FROM tickets WHERE status='open'",
    }.items():
        cur = await db.execute(q)
        stats[name] = (await cur.fetchone())[0]
    await db.close()
    return stats


# ---------- Payments ----------
async def add_payment(user_id: int, stars: int, days: int, devices: int, charge_id: str):
    db = await _connect()
    await db.execute(
        "INSERT INTO payments (user_id, stars, days, devices, charge_id, created_at) "
        "VALUES (?,?,?,?,?,?)",
        (user_id, stars, days, devices, charge_id, datetime.now().isoformat())
    )
    await db.commit()
    await db.close()


async def get_user_payments(user_id: int):
    db = await _connect()
    cur = await db.execute(
        "SELECT * FROM payments WHERE user_id=? ORDER BY id DESC", (user_id,)
    )
    rows = await cur.fetchall()
    await db.close()
    return [dict(r) for r in rows]


async def get_income_stars() -> int:
    db = await _connect()
    cur = await db.execute("SELECT COALESCE(SUM(stars), 0) FROM payments")
    total = (await cur.fetchone())[0]
    await db.close()
    return int(total or 0)

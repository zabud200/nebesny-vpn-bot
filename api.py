import hashlib
import hmac
import json
from urllib.parse import parse_qsl

from aiohttp import web
from config import BOT_TOKEN
from database import db
from utils.helpers import is_active


def validate_init_data(init_data: str, bot_token: str) -> dict | None:
    if not init_data:
        return None

    try:
        parsed = dict(parse_qsl(init_data, strict_parsing=True))
    except Exception:
        return None

    received_hash = parsed.pop("hash", "")
    if not received_hash:
        return None

    data_check_string = "\n".join(
        f"{k}={v}" for k, v in sorted(parsed.items())
    )

    secret_key = hmac.new(
        b"WebAppData", bot_token.encode(), hashlib.sha256
    ).digest()

    calculated_hash = hmac.new(
        secret_key, data_check_string.encode(), hashlib.sha256
    ).hexdigest()

    if not hmac.compare_digest(calculated_hash, received_hash):
        return None

    if "user" in parsed:
        try:
            parsed["user"] = json.loads(parsed["user"])
        except Exception:
            return None

    return parsed


def cors_headers() -> dict:
    return {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Headers": "Content-Type, X-Telegram-Init-Data",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    }


def json_response(data: dict, status: int = 200) -> web.Response:
    return web.json_response(data, status=status, headers=cors_headers())


async def get_telegram_user(request: web.Request) -> dict | None:
    init_data = request.headers.get("X-Telegram-Init-Data", "")
    parsed = validate_init_data(init_data, BOT_TOKEN)
    if not parsed or "user" not in parsed:
        return None
    return parsed["user"]


async def handle_options(request: web.Request) -> web.Response:
    return web.Response(status=204, headers=cors_headers())


async def api_me(request: web.Request) -> web.Response:
    tg_user = await get_telegram_user(request)
    if not tg_user:
        return json_response({"error": "Unauthorized"}, 401)

    user = await db.get_user(tg_user["id"])
    if not user:
        return json_response({"error": "User not found"}, 404)

    devices = await db.get_devices(tg_user["id"])
    active = is_active(user)

    return json_response({
        "telegram_id": user["telegram_id"],
        "name": " ".join(
            x for x in [user.get("first_name"), tg_user.get("last_name")] if x
        ) or "Пользователь",
        "status": user.get("status"),
        "is_active": active,
        "expires_at": user.get("access_until"),
        "devices": len(devices),
        "max_devices": user.get("max_devices", 0),
        "subscription_name": user.get("subscription_name"),
    })


async def api_vpn_config(request: web.Request) -> web.Response:
    tg_user = await get_telegram_user(request)
    if not tg_user:
        return json_response({"error": "Unauthorized"}, 401)

    user = await db.get_user(tg_user["id"])
    if not user:
        return json_response({"error": "User not found"}, 404)

    if not is_active(user):
        return json_response({"error": "Нет активной подписки"}, 403)

    devices = await db.get_devices(tg_user["id"])
    if not devices:
        return json_response({"error": "Нет устройств. Создайте в боте."}, 404)

    # Отдаём конфиг последнего устройства
    config = devices[-1].get("config", "")
    if not config:
        return json_response({"error": "Конфигурация не найдена"}, 404)

    return json_response({"config": config})


async def api_referrals(request: web.Request) -> web.Response:
    tg_user = await get_telegram_user(request)
    if not tg_user:
        return json_response({"error": "Unauthorized"}, 401)

    user = await db.get_user(tg_user["id"])
    if not user:
        return json_response({"error": "User not found"}, 404)

    all_users = await db.get_all_users()
    invited = [u for u in all_users if u.get("referrer_id") == tg_user["id"]]
    active_invited = [u for u in invited if u.get("status") == "active"]

    # Ссылка строится по username бота — можно передать через env, но проще захардкодить username
    bot_username = request.app.get("bot_username", "")
    ref_link = (
        f"https://t.me/{bot_username}?start=ref_{tg_user['id']}"
        if bot_username else ""
    )

    return json_response({
        "referral_url": ref_link,
        "total": len(invited),
        "active": len(active_invited),
        "stars_balance": user.get("stars_balance", 0),
    })


def create_app(bot_username: str = "") -> web.Application:
    app = web.Application()
    app["bot_username"] = bot_username

    app.router.add_route("OPTIONS", "/{tail:.*}", handle_options)
    app.router.add_get("/api/me", api_me)
    app.router.add_get("/api/vpn/config", api_vpn_config)
    app.router.add_get("/api/referrals", api_referrals)

    return app

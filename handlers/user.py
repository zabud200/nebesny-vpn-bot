import io
from aiogram import Router, F
from aiogram.filters import CommandStart
from aiogram.types import Message, CallbackQuery, BufferedInputFile

from config import is_admin
from database import db
from keyboards import kb
from utils.helpers import is_active, days_left, fmt_date, INSTRUCTIONS
from backend.vpn_xray import VPNBackend

router = Router()
vpn = VPNBackend()

@router.message(CommandStart())
async def cmd_start(message: Message):
    args = message.text.split()
    referrer_id = None
    if len(args) > 1 and args[1].startswith("ref_"):
        try:
            ref_id = int(args[1].replace("ref_", ""))
            if ref_id != message.from_user.id:
                referrer = await db.get_user(ref_id)
                if referrer:
                    referrer_id = ref_id
        except Exception:
            pass

    await db.create_user(
        message.from_user.id,
        message.from_user.username,
        message.from_user.first_name,
        referrer_id=referrer_id
    )
    
    await message.answer(
        "☁️ <b>Добро пожаловать в Небесный VPN!</b>\n\n"
        "Рады видеть тебя в нашем сервисе.\n\n"
        "Здесь ты можешь управлять VPN-подключением, "
        "смотреть состояние аккаунта и обращаться в поддержку.\n\n"
        "Выбери нужный раздел ниже 👇",
        reply_markup=kb.main_menu(is_admin(message.from_user.id)),
    )

@router.callback_query(F.data == "menu")
async def back_to_menu(cb: CallbackQuery):
    await cb.message.edit_text(
        "☁️ <b>Главное меню</b>\n\nВыбери нужный раздел 👇",
        reply_markup=kb.main_menu(is_admin(cb.from_user.id)),
    )
    await cb.answer()

# ---------- Connect ----------
@router.callback_query(F.data == "connect")
async def connect_start(cb: CallbackQuery):
    user = await db.get_user(cb.from_user.id)
    if not is_active(user):
        await cb.message.edit_text(
            "❌ <b>Нет активного доступа.</b>\n\n"
            "Оформите подписку в разделе «💳 Моя подписка».",
            reply_markup=kb.buy_btn(),
        )
        await cb.answer()
        return

    devices = await db.get_devices(cb.from_user.id)
    if len(devices) >= user["max_devices"]:
        await cb.message.edit_text(
            f"⚠️ <b>Достигнут лимит устройств</b> ({user['max_devices']}).\n\n"
            "Удалите одно из устройств или оформите тариф с большим количеством.",
            reply_markup=kb.back_to_menu(),
        )
        await cb.answer()
        return

    await cb.message.edit_text(
        "📱 <b>Выберите тип устройства</b>",
        reply_markup=kb.device_types(),
    )
    await cb.answer()

@router.callback_query(F.data.startswith("connect_type:"))
async def connect_type(cb: CallbackQuery):
    dtype = cb.data.split(":")[1]
    user = await db.get_user(cb.from_user.id)
    devices = await db.get_devices(cb.from_user.id)

    if not is_active(user) or len(devices) >= user["max_devices"]:
        await cb.answer("Доступ недоступен", show_alert=True)
        return

    names = {"iphone": "iPhone", "android": "Android", "windows": "Windows", "macos": "macOS"}
    same = sum(1 for d in devices if d["type"] == dtype)
    name = f"{names.get(dtype, dtype)} #{same + 1}"

    await cb.message.edit_text("⏳ Генерируем ключи на сервере...")
    
    config = await vpn.create_device_config(cb.from_user.id, dtype, name)
    
    if not config:
        await cb.message.edit_text(
            "⚠️ Ошибка v9.0 при создании ключа на сервере. Обратитесь в поддержку.",
            reply_markup=kb.back_to_menu(),
        )
        await cb.answer()
        return

    await db.add_device(cb.from_user.id, name, dtype, config)

    await cb.message.edit_text(
        f"✅ <b>Устройство добавлено!</b>\n\n"
        f"📱 <b>{name}</b>\n"
        f"🌍 Сервер: {vpn.SERVER_NAME}\n\n"
        f"🔑 <b>Ваша ссылка для подключения (нажмите, чтобы скопировать):</b>\n"
        f"<code>{config}</code>\n\n"
        f"📖 <b>Как подключиться (AmneziaVPN)</b>\n"
        f"1. Установите приложение <b>AmneziaVPN</b>.\n"
        f"2. Нажмите «+» (или «Приступим»).\n"
        f"3. Нажмите кнопку «Вставить» рядом с полем ввода ключа.\n"
        f"4. Нажмите «Подключиться».",
        reply_markup=kb.back_to_menu(),
        disable_web_page_preview=True,
    )
    await cb.answer("Готово ✅")

# ---------- Account ----------
@router.callback_query(F.data == "account")
async def account(cb: CallbackQuery):
    u = await db.get_user(cb.from_user.id)
    devices = await db.get_devices(cb.from_user.id)
    status_map = {"active": "✅ активен", "inactive": "⚪ нет доступа", "blocked": "🚫 заблокирован"}

    await cb.message.edit_text(
        f"👤 <b>Мой аккаунт</b>\n\n"
        f"🆔 Telegram ID: <code>{u['telegram_id']}</code>\n"
        f"👤 Имя: {u['first_name'] or '—'}\n"
        f"📛 Username: @{u['username'] or '—'}\n"
        f"📅 Регистрация: {fmt_date(u['registered_at'])}\n"
        f"⚡ Статус: {status_map.get(u['status'], u['status'])}\n"
        f"🗓 Доступ до: {fmt_date(u['access_until'])}\n"
        f"📱 Устройств: {len(devices)} / {u['max_devices']}\n\n"
        f"⭐ <b>Ваш баланс:</b> {u.get('stars_balance', 0)} Stars",
        reply_markup=kb.back_to_menu(),
    )
    await cb.answer()

# ---------- Devices ----------
@router.callback_query(F.data == "devices")
async def devices(cb: CallbackQuery):
    devices_list = await db.get_devices(cb.from_user.id)
    if not devices_list:
        await cb.message.edit_text(
            "📱 <b>Мои устройства</b>\n\nУ вас пока нет устройств.\nНажмите «Добавить», чтобы подключить VPN.",
            reply_markup=kb.devices_list([]),
        )
    else:
        text = "📱 <b>Мои устройства</b>\n\n"
        for d in devices_list:
            text += f"• <b>{d['name']}</b> — {d['type']}\n"
        text += "\nНажмите на устройство, чтобы удалить."
        await cb.message.edit_text(text, reply_markup=kb.devices_list(devices_list))
    await cb.answer()

@router.callback_query(F.data.startswith("device_del:"))
async def device_del(cb: CallbackQuery):
    did = int(cb.data.split(":")[1])
    d = await db.get_device(did)
    if not d or d["user_id"] != cb.from_user.id:
        await cb.answer("Не найдено", show_alert=True)
        return
    await db.delete_device(did)
    await vpn.revoke_device(d["config"])
    await cb.answer("Устройство удалено ✅")
    await devices(cb)

# ---------- Subscription ----------
@router.callback_query(F.data == "subscription")
async def subscription(cb: CallbackQuery):
    u = await db.get_user(cb.from_user.id)
    if not u or not u.get("subscription_name") or u.get("status") != "active":
        await cb.message.edit_text(
            "💳 <b>Моя подписка</b>\n\n"
            "У вас нет активной подписки.\n\n"
            "Оформить можно прямо здесь — оплата в Telegram Stars ⭐.",
            reply_markup=kb.buy_btn(),
        )
    else:
        await cb.message.edit_text(
            f"💳 <b>Моя подписка</b>\n\n"
            f"📦 Тариф: <b>{u['subscription_name']}</b>\n"
            f"📅 Начало: {fmt_date(u['subscription_start'])}\n"
            f"🗓 Окончание: {fmt_date(u['access_until'])}\n"
            f"⚡ Статус: {u['subscription_status']}\n"
            f"📱 Устройств разрешено: {u['max_devices']}\n"
            f"⏳ Осталось: {days_left(u)} дн.\n\n"
            f"⭐ <b>Баланс:</b> {u.get('stars_balance', 0)} Stars",
            reply_markup=kb.buy_btn(),
        )
    await cb.answer()

# ---------- Referral ----------
@router.callback_query(F.data == "referral_menu")
async def referral_menu(cb: CallbackQuery):
    bot_info = await cb.bot.get_me()
    ref_link = f"https://t.me/{bot_info.username}?start=ref_{cb.from_user.id}"
    
    u = await db.get_user(cb.from_user.id)
    balance = u.get("stars_balance", 0)
    
    text = (
        "🎁 <b>Пригласи друга</b>\n\n"
        f"Ваша реферальная ссылка:\n<code>{ref_link}</code>\n\n"
        "<b>Дополнительные условия:</b>\n"
        "• Друг получает скидку <b>15 ⭐</b> на первую покупку.\n"
        "• Вам начисляется <b>+30 ⭐</b> после подтверждения его оплаты.\n"
        "• За одного друга бонус можно получить только один раз.\n"
        "• Самоприглашения и повторные аккаунты не учитываются.\n"
        "• Бонусы не выдаются за одну только регистрацию.\n\n"
        f"💰 <b>Ваш баланс бонусов:</b> {balance} ⭐\n"
        "<i>(Бонусные звезды можно тратить на покупку подписок прямо в боте)</i>"
    )
    await cb.message.edit_text(text, reply_markup=kb.referral_kb(), disable_web_page_preview=True)
    await cb.answer()

# ---------- Instructions & About ----------
@router.callback_query(F.data == "instructions")
async def instructions(cb: CallbackQuery):
    await cb.message.edit_text(
        "📖 <b>Инструкция</b>\n\nВыберите вашу платформу:",
        reply_markup=kb.instructions_menu(),
    )
    await cb.answer()

@router.callback_query(F.data.startswith("instr:"))
async def instr_item(cb: CallbackQuery):
    key = cb.data.split(":")[1]
    if key == "help":
        text = (
            "❗ <b>Что делать, если не работает</b>\n\n"
            "1. Убедитесь, что доступ активен (раздел «Мой аккаунт»).\n"
            "2. Удалите и заново добавьте устройство.\n"
            "3. Проверьте, что ключ вставлен без пробелов.\n"
            "4. Перезапустите приложение AmneziaVPN.\n\n"
            "Если не помогло — напишите в поддержку."
        )
    else:
        text = INSTRUCTIONS.get(key, "Инструкция не найдена.")
    await cb.message.edit_text(text, reply_markup=kb.back_to_menu())
    await cb.answer()

@router.callback_query(F.data == "about")
async def about(cb: CallbackQuery):
    await cb.message.edit_text(
        "ℹ️ <b>О сервисе</b>\n\n"
        "<b>Небесный VPN</b> ☁️\n"
        "Удобное управление VPN-подключением прямо в Telegram.\n\n"
        "🌍 Сервер: Нидерланды (XRay) 🇳🇱\n"
        "📱 Поддержка: iPhone, Android, Windows, macOS\n"
        "🔒 Индивидуальные ключи для каждого устройства\n\n"
        "Просто. Удобно. Современно.",
        reply_markup=kb.back_to_menu(),
    )
    await cb.answer()

@router.callback_query(F.data == "admin_panel")
async def open_admin(cb: CallbackQuery):
    if not is_admin(cb.from_user.id):
        await cb.answer("Нет доступа", show_alert=True)
        return
    await cb.message.edit_text("🛠 <b>Админ-панель</b>", reply_markup=kb.admin_menu())
    await cb.answer()import io
from aiogram import Router, F
from aiogram.filters import CommandStart
from aiogram.types import Message, CallbackQuery, BufferedInputFile

from config import is_admin
from database import db
from keyboards import kb
from utils.helpers import is_active, days_left, fmt_date, INSTRUCTIONS
from backend.vpn_xray import VPNBackend

router = Router()
vpn = VPNBackend()

@router.message(CommandStart())
async def cmd_start(message: Message):
    args = message.text.split()
    referrer_id = None
    if len(args) > 1 and args[1].startswith("ref_"):
        try:
            ref_id = int(args[1].replace("ref_", ""))
            if ref_id != message.from_user.id:
                referrer = await db.get_user(ref_id)
                if referrer:
                    referrer_id = ref_id
        except Exception:
            pass

    await db.create_user(
        message.from_user.id,
        message.from_user.username,
        message.from_user.first_name,
        referrer_id=referrer_id
    )
    
    await message.answer(
        "☁️ <b>Добро пожаловать в Небесный VPN!</b>\n\n"
        "Рады видеть тебя в нашем сервисе.\n\n"
        "Здесь ты можешь управлять VPN-подключением, "
        "смотреть состояние аккаунта и обращаться в поддержку.\n\n"
        "Выбери нужный раздел ниже 👇",
        reply_markup=kb.main_menu(is_admin(message.from_user.id)),
    )

@router.callback_query(F.data == "menu")
async def back_to_menu(cb: CallbackQuery):
    await cb.message.edit_text(
        "☁️ <b>Главное меню</b>\n\nВыбери нужный раздел 👇",
        reply_markup=kb.main_menu(is_admin(cb.from_user.id)),
    )
    await cb.answer()

# ---------- Connect ----------
@router.callback_query(F.data == "connect")
async def connect_start(cb: CallbackQuery):
    user = await db.get_user(cb.from_user.id)
    if not is_active(user):
        await cb.message.edit_text(
            "❌ <b>Нет активного доступа.</b>\n\n"
            "Оформите подписку в разделе «💳 Моя подписка».",
            reply_markup=kb.buy_btn(),
        )
        await cb.answer()
        return

    devices = await db.get_devices(cb.from_user.id)
    if len(devices) >= user["max_devices"]:
        await cb.message.edit_text(
            f"⚠️ <b>Достигнут лимит устройств</b> ({user['max_devices']}).\n\n"
            "Удалите одно из устройств или оформите тариф с большим количеством.",
            reply_markup=kb.back_to_menu(),
        )
        await cb.answer()
        return

    await cb.message.edit_text(
        "📱 <b>Выберите тип устройства</b>",
        reply_markup=kb.device_types(),
    )
    await cb.answer()

@router.callback_query(F.data.startswith("connect_type:"))
async def connect_type(cb: CallbackQuery):
    dtype = cb.data.split(":")[1]
    user = await db.get_user(cb.from_user.id)
    devices = await db.get_devices(cb.from_user.id)

    if not is_active(user) or len(devices) >= user["max_devices"]:
        await cb.answer("Доступ недоступен", show_alert=True)
        return

    names = {"iphone": "iPhone", "android": "Android", "windows": "Windows", "macos": "macOS"}
    same = sum(1 for d in devices if d["type"] == dtype)
    name = f"{names.get(dtype, dtype)} #{same + 1}"

    await cb.message.edit_text("⏳ Генерируем ключи на сервере...")
    
    config = await vpn.create_device_config(cb.from_user.id, dtype, name)
    
    if not config:
        await cb.message.edit_text(
            "⚠️ Ошибка v9.0 при создании ключа на сервере. Обратитесь в поддержку.",
            reply_markup=kb.back_to_menu(),
        )
        await cb.answer()
        return

    await db.add_device(cb.from_user.id, name, dtype, config)

    await cb.message.edit_text(
        f"✅ <b>Устройство добавлено!</b>\n\n"
        f"📱 <b>{name}</b>\n"
        f"🌍 Сервер: {vpn.SERVER_NAME}\n\n"
        f"🔑 <b>Ваша ссылка для подключения (нажмите, чтобы скопировать):</b>\n"
        f"<code>{config}</code>\n\n"
        f"📖 <b>Как подключиться (AmneziaVPN)</b>\n"
        f"1. Установите приложение <b>AmneziaVPN</b>.\n"
        f"2. Нажмите «+» (или «Приступим»).\n"
        f"3. Нажмите кнопку «Вставить» рядом с полем ввода ключа.\n"
        f"4. Нажмите «Подключиться».",
        reply_markup=kb.back_to_menu(),
        disable_web_page_preview=True,
    )
    await cb.answer("Готово ✅")

# ---------- Account ----------
@router.callback_query(F.data == "account")
async def account(cb: CallbackQuery):
    u = await db.get_user(cb.from_user.id)
    devices = await db.get_devices(cb.from_user.id)
    status_map = {"active": "✅ активен", "inactive": "⚪ нет доступа", "blocked": "🚫 заблокирован"}

    await cb.message.edit_text(
        f"👤 <b>Мой аккаунт</b>\n\n"
        f"🆔 Telegram ID: <code>{u['telegram_id']}</code>\n"
        f"👤 Имя: {u['first_name'] or '—'}\n"
        f"📛 Username: @{u['username'] or '—'}\n"
        f"📅 Регистрация: {fmt_date(u['registered_at'])}\n"
        f"⚡ Статус: {status_map.get(u['status'], u['status'])}\n"
        f"🗓 Доступ до: {fmt_date(u['access_until'])}\n"
        f"📱 Устройств: {len(devices)} / {u['max_devices']}\n\n"
        f"⭐ <b>Ваш баланс:</b> {u.get('stars_balance', 0)} Stars",
        reply_markup=kb.back_to_menu(),
    )
    await cb.answer()

# ---------- Devices ----------
@router.callback_query(F.data == "devices")
async def devices(cb: CallbackQuery):
    devices_list = await db.get_devices(cb.from_user.id)
    if not devices_list:
        await cb.message.edit_text(
            "📱 <b>Мои устройства</b>\n\nУ вас пока нет устройств.\nНажмите «Добавить», чтобы подключить VPN.",
            reply_markup=kb.devices_list([]),
        )
    else:
        text = "📱 <b>Мои устройства</b>\n\n"
        for d in devices_list:
            text += f"• <b>{d['name']}</b> — {d['type']}\n"
        text += "\nНажмите на устройство, чтобы удалить."
        await cb.message.edit_text(text, reply_markup=kb.devices_list(devices_list))
    await cb.answer()

@router.callback_query(F.data.startswith("device_del:"))
async def device_del(cb: CallbackQuery):
    did = int(cb.data.split(":")[1])
    d = await db.get_device(did)
    if not d or d["user_id"] != cb.from_user.id:
        await cb.answer("Не найдено", show_alert=True)
        return
    await db.delete_device(did)
    await vpn.revoke_device(d["config"])
    await cb.answer("Устройство удалено ✅")
    await devices(cb)

# ---------- Subscription ----------
@router.callback_query(F.data == "subscription")
async def subscription(cb: CallbackQuery):
    u = await db.get_user(cb.from_user.id)
    if not u or not u.get("subscription_name") or u.get("status") != "active":
        await cb.message.edit_text(
            "💳 <b>Моя подписка</b>\n\n"
            "У вас нет активной подписки.\n\n"
            "Оформить можно прямо здесь — оплата в Telegram Stars ⭐.",
            reply_markup=kb.buy_btn(),
        )
    else:
        await cb.message.edit_text(
            f"💳 <b>Моя подписка</b>\n\n"
            f"📦 Тариф: <b>{u['subscription_name']}</b>\n"
            f"📅 Начало: {fmt_date(u['subscription_start'])}\n"
            f"🗓 Окончание: {fmt_date(u['access_until'])}\n"
            f"⚡ Статус: {u['subscription_status']}\n"
            f"📱 Устройств разрешено: {u['max_devices']}\n"
            f"⏳ Осталось: {days_left(u)} дн.\n\n"
            f"⭐ <b>Баланс:</b> {u.get('stars_balance', 0)} Stars",
            reply_markup=kb.buy_btn(),
        )
    await cb.answer()

# ---------- Referral ----------
@router.callback_query(F.data == "referral_menu")
async def referral_menu(cb: CallbackQuery):
    bot_info = await cb.bot.get_me()
    ref_link = f"https://t.me/{bot_info.username}?start=ref_{cb.from_user.id}"
    
    u = await db.get_user(cb.from_user.id)
    balance = u.get("stars_balance", 0)
    
    text = (
        "🎁 <b>Пригласи друга</b>\n\n"
        f"Ваша реферальная ссылка:\n<code>{ref_link}</code>\n\n"
        "<b>Дополнительные условия:</b>\n"
        "• Друг получает скидку <b>15 ⭐</b> на первую покупку.\n"
        "• Вам начисляется <b>+30 ⭐</b> после подтверждения его оплаты.\n"
        "• За одного друга бонус можно получить только один раз.\n"
        "• Самоприглашения и повторные аккаунты не учитываются.\n"
        "• Бонусы не выдаются за одну только регистрацию.\n\n"
        f"💰 <b>Ваш баланс бонусов:</b> {balance} ⭐\n"
        "<i>(Бонусные звезды можно тратить на покупку подписок прямо в боте)</i>"
    )
    await cb.message.edit_text(text, reply_markup=kb.referral_kb(), disable_web_page_preview=True)
    await cb.answer()

# ---------- Instructions & About ----------
@router.callback_query(F.data == "instructions")
async def instructions(cb: CallbackQuery):
    await cb.message.edit_text(
        "📖 <b>Инструкция</b>\n\nВыберите вашу платформу:",
        reply_markup=kb.instructions_menu(),
    )
    await cb.answer()

@router.callback_query(F.data.startswith("instr:"))
async def instr_item(cb: CallbackQuery):
    key = cb.data.split(":")[1]
    if key == "help":
        text = (
            "❗ <b>Что делать, если не работает</b>\n\n"
            "1. Убедитесь, что доступ активен (раздел «Мой аккаунт»).\n"
            "2. Удалите и заново добавьте устройство.\n"
            "3. Проверьте, что ключ вставлен без пробелов.\n"
            "4. Перезапустите приложение AmneziaVPN.\n\n"
            "Если не помогло — напишите в поддержку."
        )
    else:
        text = INSTRUCTIONS.get(key, "Инструкция не найдена.")
    await cb.message.edit_text(text, reply_markup=kb.back_to_menu())
    await cb.answer()

@router.callback_query(F.data == "about")
async def about(cb: CallbackQuery):
    await cb.message.edit_text(
        "ℹ️ <b>О сервисе</b>\n\n"
        "<b>Небесный VPN</b> ☁️\n"
        "Удобное управление VPN-подключением прямо в Telegram.\n\n"
        "🌍 Сервер: Нидерланды (XRay) 🇳🇱\n"
        "📱 Поддержка: iPhone, Android, Windows, macOS\n"
        "🔒 Индивидуальные ключи для каждого устройства\n\n"
        "Просто. Удобно. Современно.",
        reply_markup=kb.back_to_menu(),
    )
    await cb.answer()

@router.callback_query(F.data == "admin_panel")
async def open_admin(cb: CallbackQuery):
    if not is_admin(cb.from_user.id):
        await cb.answer("Нет доступа", show_alert=True)
        return
    await cb.message.edit_text("🛠 <b>Админ-панель</b>", reply_markup=kb.admin_menu())
    await cb.answer()

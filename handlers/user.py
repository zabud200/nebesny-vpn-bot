from aiogram import Router, F
from aiogram.filters import CommandStart
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from config import is_admin
from database import db
from keyboards import kb
from utils.helpers import is_active, days_left, fmt_date, INSTRUCTIONS
from backend.vpn_xray import VPNBackend

router = Router()
vpn = VPNBackend()

class PromoState(StatesGroup):
    waiting_code = State()

@router.message(CommandStart())
async def cmd_start(message: Message):
    args = message.text.split()
    referrer_id = None
    if len(args) > 1 and args[1].startswith("ref_"):
        try:
            ref_id = int(args[1].replace("ref_", ""))
            if ref_id != message.from_user.id:
                referrer = await db.get_user(ref_id)
                if referrer: referrer_id = ref_id
        except: pass

    is_new = await db.create_user(message.from_user.id, message.from_user.username, message.from_user.first_name, referrer_id=referrer_id)
    
    if is_new:
        # Приветствие только для новых
        await message.answer(
            f"👋 <b>Привет, {message.from_user.first_name}!</b>\n\n"
            "Добро пожаловать в <b>Небесный VPN</b> ☁️\n"
            "Мы рады, что ты с нами! Здесь ты можешь подключить быстрый и безопасный VPN, "
            "управлять своими устройствами и получать поддержку.\n\n"
            "Если у тебя есть вопросы, жми «🆘 Поддержка»."
        )

    await message.answer(
        "☁️ <b>Главное меню</b>\n\nВыбери нужный раздел 👇",
        reply_markup=kb.main_menu(is_admin(message.from_user.id)),
    )

@router.callback_query(F.data == "menu")
async def back_to_menu(cb: CallbackQuery):
    await cb.message.edit_text("☁️ <b>Главное меню</b>\n\nВыбери нужный раздел 👇", reply_markup=kb.main_menu(is_admin(cb.from_user.id)))
    await cb.answer()

@router.callback_query(F.data == "connect")
async def connect_start(cb: CallbackQuery):
    user = await db.get_user(cb.from_user.id)
    if not is_active(user):
        await cb.message.edit_text("❌ <b>Нет активного доступа.</b>\n\nОформите подписку.", reply_markup=kb.buy_btn())
        await cb.answer()
        return
    devices = await db.get_devices(cb.from_user.id)
    if len(devices) >= user["max_devices"]:
        await cb.message.edit_text(f"⚠️ <b>Достигнут лимит устройств</b> ({user['max_devices']}).", reply_markup=kb.back_to_menu())
        await cb.answer()
        return
    await cb.message.edit_text("📱 <b>Выберите тип устройства</b>", reply_markup=kb.device_types())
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
        await cb.message.edit_text("⚠️ Ошибка при создании ключа. Обратитесь в поддержку.", reply_markup=kb.back_to_menu())
        await cb.answer()
        return
    await db.add_device(cb.from_user.id, name, dtype, config)
    await cb.message.edit_text(f"✅ <b>Устройство добавлено!</b>\n\n📱 <b>{name}</b>\n🌍 Сервер: {vpn.SERVER_NAME}\n\n🔑 <b>Ваша ссылка:</b>\n<code>{config}</code>\n\n📖 <b>Как подключиться (AmneziaVPN)</b>\n1. Установите приложение.\n2. Нажмите «+».\n3. Выберите «Вставить».\n4. Подключитесь.", reply_markup=kb.back_to_menu(), disable_web_page_preview=True)
    await cb.answer("Готово ✅")

@router.callback_query(F.data == "account")
async def account(cb: CallbackQuery):
    u = await db.get_user(cb.from_user.id)
    devices = await db.get_devices(cb.from_user.id)
    status_map = {"active": "✅ активен", "inactive": "⚪ нет доступа", "blocked": "🚫 заблокирован"}
    await cb.message.edit_text(f"👤 <b>Мой аккаунт</b>\n\n🆔 ID: <code>{u['telegram_id']}</code>\n👤 Имя: {u['first_name'] or '—'}\n📅 Регистрация: {fmt_date(u['registered_at'])}\n⚡ Статус: {status_map.get(u['status'], u['status'])}\n🗓 Доступ до: {fmt_date(u['access_until'])}\n📱 Устройств: {len(devices)} / {u['max_devices']}\n\n⭐ <b>Баланс:</b> {u.get('stars_balance', 0)} Stars", reply_markup=kb.back_to_menu())
    await cb.answer()

@router.callback_query(F.data == "devices")
async def devices(cb: CallbackQuery):
    devices_list = await db.get_devices(cb.from_user.id)
    if not devices_list:
        await cb.message.edit_text("📱 <b>Мои устройства</b>\n\nУ вас пока нет устройств.", reply_markup=kb.devices_list([]))
    else:
        text = "📱 <b>Мои устройства</b>\n\n"
        for d in devices_list: text += f"• <b>{d['name']}</b> — {d['type']}\n"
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
    await cb.message.edit_text("⏳ Удаляем устройство с сервера...")
    await vpn.revoke_device(d["config"]) # Удаляем с сервера
    await db.delete_device(did)          # Удаляем из БД
    await cb.answer("Устройство удалено ✅")
    await devices(cb)

@router.callback_query(F.data == "subscription")
async def subscription(cb: CallbackQuery):
    u = await db.get_user(cb.from_user.id)
    if not u or not u.get("subscription_name") or u.get("status") != "active":
        await cb.message.edit_text("💳 <b>Моя подписка</b>\n\nУ вас нет активной подписки.", reply_markup=kb.buy_btn())
    else:
        await cb.message.edit_text(f"💳 <b>Моя подписка</b>\n\n📦 Тариф: <b>{u['subscription_name']}</b>\n📅 Начало: {fmt_date(u['subscription_start'])}\n🗓 Окончание: {fmt_date(u['access_until'])}\n⏳ Осталось: {days_left(u)} дн.\n📱 Устройств: {u['max_devices']}\n\n⭐ <b>Баланс:</b> {u.get('stars_balance', 0)} Stars", reply_markup=kb.buy_btn())
    await cb.answer()

@router.callback_query(F.data == "referral_menu")
async def referral_menu(cb: CallbackQuery):
    bot_info = await cb.bot.get_me()
    ref_link = f"https://t.me/{bot_info.username}?start=ref_{cb.from_user.id}"
    u = await db.get_user(cb.from_user.id)
    await cb.message.edit_text(f"🎁 <b>Пригласи друга</b>\n\nВаша ссылка:\n<code>{ref_link}</code>\n\n• Друг получает скидку <b>15 ⭐</b>\n• Вам начисляется <b>+30 ⭐</b> после его оплаты.\n\n💰 <b>Ваш баланс:</b> {u.get('stars_balance', 0)} ⭐", reply_markup=kb.referral_kb(), disable_web_page_preview=True)
    await cb.answer()

# --- ПРОМОКОДЫ ---
@router.callback_query(F.data == "promo_menu")
async def promo_menu(cb: CallbackQuery):
    await cb.message.edit_text("🎟 <b>Промокоды</b>\n\nЗдесь вы можете активировать промокод и получить скидку на подписку.", reply_markup=kb.promo_menu_kb())
    await cb.answer()

@router.callback_query(F.data == "enter_promo")
async def enter_promo(cb: CallbackQuery, state: FSMContext):
    await state.set_state(PromoState.waiting_code)
    await cb.message.edit_text("✏️ Отправьте промокод одним сообщением:", reply_markup=kb.back_to_menu())
    await cb.answer()

@router.message(PromoState.waiting_code)
async def check_promo_code(message: Message, state: FSMContext):
    code = message.text.strip().upper()
    promo = await db.check_promo(code)
    if promo:
        await db.use_promo(code)
        await db.add_stars(message.from_user.id, promo["discount"])
        await message.answer(f"✅ Промокод активирован!\nВам начислено <b>{promo['discount']} ⭐</b> на баланс.", reply_markup=kb.back_to_menu())
    else:
        await message.answer("❌ Неверный промокод или он закончился.", reply_markup=kb.back_to_menu())
    await state.clear()

@router.callback_query(F.data == "instructions")
async def instructions(cb: CallbackQuery):
    await cb.message.edit_text("📖 <b>Инструкция</b>\n\nВыберите платформу:", reply_markup=kb.instructions_menu())
    await cb.answer()

@router.callback_query(F.data.startswith("instr:"))
async def instr_item(cb: CallbackQuery):
    key = cb.data.split(":")[1]
    if key == "help": text = "❗ <b>Если не работает</b>\n\n1. Проверьте доступ.\n2. Пересоздайте устройство.\n3. Перезапустите AmneziaVPN."
    else: text = INSTRUCTIONS.get(key, "Инструкция не найдена.")
    await cb.message.edit_text(text, reply_markup=kb.back_to_menu())
    await cb.answer()

@router.callback_query(F.data == "about")
async def about(cb: CallbackQuery):
    await cb.message.edit_text("ℹ️ <b>О сервисе</b>\n\n<b>Небесный VPN</b> ☁️\n🌍 Сервер: Нидерланды 🇳🇱\n🔒 Индивидуальные ключи\n\nПросто. Удобно. Современно.", reply_markup=kb.back_to_menu())
    await cb.answer()

@router.callback_query(F.data == "admin_panel")
async def open_admin(cb: CallbackQuery):
    if not is_admin(cb.from_user.id):
        await cb.answer("Нет доступа", show_alert=True)
        return
    await cb.message.edit_text("🛠 <b>Админ-панель</b>", reply_markup=kb.admin_menu())
    await cb.answer()

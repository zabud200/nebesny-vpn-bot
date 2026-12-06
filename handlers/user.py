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

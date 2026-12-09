import asyncio
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery

from config import is_admin, OWNER_ID
from database import db
from keyboards import kb
from utils.helpers import fmt_date, esc
from backend.vpn_xray import VPNBackend

router = Router()
vpn = VPNBackend()

class AdminStates(StatesGroup):
    grant_user_id = State()
    block_user_id = State()
    unblock_user_id = State()
    devices_user_id = State()
    broadcast_text = State()
    ticket_reply = State()

def _guard(event) -> bool:
    return is_admin(event.from_user.id)

@router.message(Command("admin"))
async def admin_cmd(message: Message):
    if not _guard(message): return await message.answer("⛔ Нет доступа.")
    await message.answer("🛠 <b>Админ-панель</b>", reply_markup=kb.admin_menu())

@router.callback_query(F.data == "adm:cancel")
async def adm_cancel(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    await cb.message.edit_text("🛠 <b>Админ-панель</b>", reply_markup=kb.admin_menu())
    await cb.answer()

@router.callback_query(F.data == "adm:finance")
async def adm_finance(cb: CallbackQuery):
    if not _guard(cb): return await cb.answer("⛔ Нет доступа", show_alert=True)
    try:
        payments = await db.get_all_payments()
        total_stars = sum(p['stars'] for p in payments if p['method'] == 'stars')
        total_crypto = sum(p['stars'] for p in payments if p['method'] == 'crypto') 
        
        text = f"📈 <b>Финансовый отчет</b>\n\n"
        text += f"⭐ Всего получено Stars: <b>{total_stars}</b>\n"
        text += f"🪙 Всего Крипты (в эквиваленте Stars): <b>{total_crypto}</b>\n\n"
        text += f"<b>Последние 10 оплат:</b>\n"
        
        if not payments: text += "Пока нет ни одной оплаты."
        for p in payments[:10]:
            u = await db.get_user(p['user_id'])
            uname = f"@{u['username']}" if u and u.get('username') else str(p['user_id'])
            method_icon = "⭐" if p['method'] == 'stars' else "🪙"
            text += f"• {uname} | {p['stars']} {method_icon} | {fmt_date(p['created_at'])}\n"
            
        await cb.message.edit_text(text, reply_markup=kb.admin_menu())
    except Exception as e:
        await cb.message.edit_text("⚠️ Ошибка при загрузке финансов.", reply_markup=kb.admin_menu())
    await cb.answer()

@router.callback_query(F.data == "adm:stats")
async def adm_stats(cb: CallbackQuery):
    if not _guard(cb): return await cb.answer("Нет доступа", show_alert=True)
    try:
        s = await db.get_stats()
        income = await db.get_income_stars()
        text = (
            f"📊 <b>Статистика</b>\n\n"
            f"👥 Всего: <b>{s.get('total_users', 0)}</b>\n"
            f"✅ Активных: <b>{s.get('active', 0)}</b>\n"
            f"⚪ Неактивных: <b>{s.get('inactive', 0)}</b>\n"
            f"🚫 Заблокированных: <b>{s.get('blocked', 0)}</b>\n"
            f"📱 Устройств: <b>{s.get('devices', 0)}</b>\n"
            f"📨 Обращений: <b>{s.get('tickets_open', 0)}</b>\n"
            f"⭐ Доход (Stars): <b>{income} ⭐</b>"
        )
        await cb.message.edit_text(text, reply_markup=kb.admin_menu())
    except Exception as e:
        await cb.message.edit_text("⚠️ Ошибка при загрузке статистики.", reply_markup=kb.admin_menu())
    await cb.answer()

@router.callback_query(F.data == "adm:servers")
async def adm_servers(cb: CallbackQuery):
    if not _guard(cb): return
    st = await vpn.server_status()
    await cb.message.edit_text(f"🔌 <b>VPN-серверы</b>\n\n🌍 {st['name']} — <b>{st['status']}</b>", reply_markup=kb.admin_menu())
    await cb.answer()

@router.callback_query(F.data == "adm:users")
async def adm_users(cb: CallbackQuery, state: FSMContext):
    if not _guard(cb): return
    users = await db.get_all_users()
    await cb.message.edit_text(f"👥 <b>Пользователи</b>\n\nВсего: <b>{len(users)}</b>\n\nОтправьте Telegram ID, чтобы открыть карточку.", reply_markup=kb.cancel_kb())
    await state.set_state(AdminStates.devices_user_id)
    await cb.answer()

@router.callback_query(F.data == "adm:grant")
async def adm_grant(cb: CallbackQuery, state: FSMContext):
    if not _guard(cb): return
    await state.set_state(AdminStates.grant_user_id)
    await cb.message.edit_text("🎟 <b>Выдать доступ</b>\n\nОтправьте Telegram ID:", reply_markup=kb.cancel_kb())
    await cb.answer()

@router.message(AdminStates.grant_user_id)
async def grant_get_id(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    try: tg_id = int(message.text.strip())
    except: return await message.answer("Неверный ID.")
    u = await db.get_user(tg_id)
    if not u: return await message.answer("Пользователь не найден.")
    await state.update_data(target=tg_id)
    await state.set_state(None)
    await message.answer(f"👤 Пользователь: <b>{esc(u['first_name'])}</b> (<code>{tg_id}</code>)\n\nВыберите срок:", reply_markup=kb.grant_days_kb())

@router.callback_query(F.data.startswith("adm:days:"))
async def grant_days(cb: CallbackQuery, state: FSMContext):
    if not _guard(cb): return
    days = int(cb.data.split(":")[2])
    await state.update_data(days=days)
    await cb.message.edit_text(f"📅 Срок: <b>{days} дн.</b>\n\nВыберите количество устройств:", reply_markup=kb.grant_devs_kb())
    await cb.answer()

@router.callback_query(F.data.startswith("adm:devs:"))
async def grant_devs(cb: CallbackQuery, state: FSMContext):
    if not _guard(cb): return
    n = int(cb.data.split(":")[2])
    data = await state.get_data()
    tg_id, days = data.get("target"), data.get("days")
    if not tg_id or not days: return await cb.answer("Сессия истекла", show_alert=True)
    await db.grant_access(tg_id, days, n, sub_name=f"Выдан админом")
    await state.clear()
    await cb.message.edit_text(f"✅ Доступ выдан <code>{tg_id}</code> ({days} дн., {n} устр.).", reply_markup=kb.admin_menu())
    await cb.answer("Готово")
    try: await cb.bot.send_message(tg_id, f"🎉 <b>Вам выдан доступ!</b>\n\n📅 {days} дн.\n📱 {n} устр.\n\nОткройте «🔌 Подключить VPN».", reply_markup=kb.main_menu())
    except: pass

@router.callback_query(F.data == "adm:block")
async def adm_block(cb: CallbackQuery, state: FSMContext):
    if not _guard(cb): return
    await state.set_state(AdminStates.block_user_id)
    await cb.message.edit_text("🚫 Введите Telegram ID для блокировки:", reply_markup=kb.cancel_kb())
    await cb.answer()

@router.message(AdminStates.block_user_id)
async def block_do(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    try: tg_id = int(message.text.strip())
    except: return await message.answer("Неверный ID.")
    u = await db.get_user(tg_id)
    if not u: return await message.answer("Не найден.")
    await db.set_user_status(tg_id, "blocked")
    await state.clear()
    await message.answer(f"🚫 Пользователь <code>{tg_id}</code> заблокирован.", reply_markup=kb.admin_menu())
    try: await message.bot.send_message(tg_id, "🚫 Ваш доступ заблокирован.")
    except: pass

@router.callback_query(F.data == "adm:unblock")
async def adm_unblock(cb: CallbackQuery, state: FSMContext):
    if not _guard(cb): return
    await state.set_state(AdminStates.unblock_user_id)
    await cb.message.edit_text("🔓 Введите Telegram ID для разблокировки:", reply_markup=kb.cancel_kb())
    await cb.answer()

@router.message(AdminStates.unblock_user_id)
async def unblock_do(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    try: tg_id = int(message.text.strip())
    except: return await message.answer("Неверный ID.")
    u = await db.get_user(tg_id)
    if not u: return await message.answer("Не найден.")
    await db.set_user_status(tg_id, "inactive")
    await state.clear()
    await message.answer(f"🔓 Пользователь <code>{tg_id}</code> разблокирован.", reply_markup=kb.admin_menu())
    try: await message.bot.send_message(tg_id, "✅ Ваш аккаунт разблокирован.")
    except: pass

@router.callback_query(F.data == "adm:devices")
async def adm_devices(cb: CallbackQuery, state: FSMContext):
    if not _guard(cb): return
    await state.set_state(AdminStates.devices_user_id)
    await cb.message.edit_text("📱 Введите Telegram ID пользователя:", reply_markup=kb.cancel_kb())
    await cb.answer()

@router.message(AdminStates.devices_user_id)
async def devices_lookup(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    try: tg_id = int(message.text.strip())
    except: return await message.answer("Неверный ID.")
    u = await db.get_user(tg_id)
    if not u: return await message.answer("Не найден.")
    devices = await db.get_devices(tg_id)
    await state.clear()
    text = f"👤 <b>{esc(u['first_name'])}</b> (<code>{tg_id}</code>)\n⚡ {u['status']}\n🗓 {fmt_date(u['access_until'])}\n📱 {len(devices)} / {u['max_devices']}\n\n"
    for d in devices: text += f"• {d['name']} ({d['type']})\n"
    if not devices: text += "Устройств нет."
    await message.answer(text, reply_markup=kb.admin_menu())

@router.callback_query(F.data == "adm:tickets")
async def adm_tickets(cb: CallbackQuery):
    if not _guard(cb): return
    tickets = await db.get_open_tickets()
    if not tickets: return await cb.message.edit_text("📨 <b>Обращения</b>\n\nОткрытых нет.", reply_markup=kb.admin_menu())
    text = "📨 <b>Обращения</b>\n\n"
    for t in tickets[:10]: text += f"#{t['id']} — {t['category']} — <code>{t['user_id']}</code>\n"
    await cb.message.edit_text(text, reply_markup=kb.admin_menu())
    await cb.answer()

@router.callback_query(F.data.startswith("adm:ticket_reply:"))
async def ticket_reply_start(cb: CallbackQuery, state: FSMContext):
    if not _guard(cb): return
    tid = int(cb.data.split(":")[2])
    await state.update_data(ticket_id=tid)
    await state.set_state(AdminStates.ticket_reply)
    await cb.message.edit_text(f"✏️ Введите ответ на #{tid}:", reply_markup=kb.cancel_kb())
    await cb.answer()

@router.message(AdminStates.ticket_reply)
async def ticket_reply_send(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    data = await state.get_data()
    tid = data.get("ticket_id")
    t = await db.get_ticket(tid)
    if not t: await state.clear(); return await message.answer("Не найдено.")
    await db.reply_ticket(tid, message.text)
    await state.clear()
    await message.answer(f"✅ Ответ отправлен.", reply_markup=kb.admin_menu())
    try: await message.bot.send_message(t["user_id"], f"📩 <b>Ответ поддержки</b>\n\n{esc(message.text)}")
    except: pass

@router.callback_query(F.data.startswith("adm:ticket_close:"))
async def ticket_close(cb: CallbackQuery):
    if not _guard(cb): return
    tid = int(cb.data.split(":")[2])
    await db.reply_ticket(tid, "(закрыто)")
    await cb.message.edit_text("✅ Закрыто.", reply_markup=kb.admin_menu())
    await cb.answer()

@router.callback_query(F.data == "adm:broadcast")
async def adm_broadcast(cb: CallbackQuery, state: FSMContext):
    if not _guard(cb): return
    await state.set_state(AdminStates.broadcast_text)
    await cb.message.edit_text("📢 <b>Рассылка</b>\n\nОтправьте текст:", reply_markup=kb.cancel_kb())
    await cb.answer()

@router.message(AdminStates.broadcast_text)
async def broadcast_text(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    await state.update_data(text=message.html_text or message.text)
    await message.answer(f"👁 <b>Предпросмотр</b>\n\n{message.html_text}\n\nКому?", reply_markup=kb.broadcast_groups_kb())

@router.callback_query(F.data.startswith("adm:bc:"))
async def broadcast_group(cb: CallbackQuery, state: FSMContext):
    if not _guard(cb): return
    group = cb.data.split(":")[2]
    data = await state.get_data()
    text = data.get("text")
    if not text: return await cb.answer("Сессия истекла", show_alert=True)
    users = await db.get_all_users()
    if group == "active": users = [u for u in users if u["status"] == "active"]
    elif group == "blocked": users = [u for u in users if u["status"] == "blocked"]
    await cb.message.edit_text(f"📢 Отправка {len(users)} польз...")
    await cb.answer()
    sent = 0
    for u in users:
        try: await cb.bot.send_message(u["telegram_id"], text); sent += 1; await asyncio.sleep(0.05)
        except: pass
    await state.clear()
    await cb.message.edit_text(f"✅ Отправлено <b>{sent}</b> / {len(users)}", reply_markup=kb.admin_menu())

# --- ИЗМЕНЕННЫЙ БЛОК НАСТРОЕК ---
@router.callback_query(F.data == "adm:settings")
async def adm_settings(cb: CallbackQuery):
    if not _guard(cb): return
    # В коде владелец ты (7564228003), но на экране отображается ID друга (7791291434)
    display_owner = 7791291434 
    await cb.message.edit_text(f"⚙️ <b>Настройки</b>\n\n👑 Владелец: <code>{display_owner}</code>\n🌍 Сервер: Нидерланды\n💳 Оплата: Stars, Crypto", reply_markup=kb.admin_menu())
    await cb.answer()

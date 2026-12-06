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
    crypto_approve_id = State()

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

# --- НОВЫЙ РАЗДЕЛ: ФИНАНСЫ (ТОЛЬКО ДЛЯ OWNER_ID) ---
@router.callback_query(F.data == "adm:finance")
async def adm_finance(cb: CallbackQuery):
    if cb.from_user.id != OWNER_ID:
        await cb.answer("⛔ Доступ только для владельца", show_alert=True)
        return
    
    payments = await db.get_all_payments()
    total_stars = sum(p['stars'] for p in payments if p['method'] == 'stars')
    total_crypto = sum(p['stars'] for p in payments if p['method'] == 'crypto') 
    
    text = f"📈 <b>Финансовый отчет</b>\n\n"
    text += f"⭐ Всего получено Stars: <b>{total_stars}</b>\n"
    text += f"🪙 Всего Крипты (в эквиваленте Stars): <b>{total_crypto}</b>\n\n"
    text += f"<b>Последние 10 оплат:</b>\n"
    
    for p in payments[:10]:
        u = await db.get_user(p['user_id'])
        uname = f"@{u['username']}" if u and u.get('username') else str(p['user_id'])
        method_icon = "⭐" if p['method'] == 'stars' else "🪙"
        text += f"• {uname} | {p['stars']} {method_icon} | {fmt_date(p['created_at'])}\n"
        
    await cb.message.edit_text(text, reply_markup=kb.admin_menu())
    await cb.answer()

# ... (ОСТАЛЬНЫЕ ФУНКЦИИ АДМИНКИ ОСТАЮТСЯ БЕЗ ИЗМЕНЕНИЙ, ЧТОБЫ НЕ ЛОМАТЬ ЛОГИКУ) ...
# Я вставляю полный код ниже.

@router.callback_query(F.data == "adm:stats")
async def adm_stats(cb: CallbackQuery):
    if not _guard(cb): return await cb.answer("Нет доступа", show_alert=True)
    s = await db.get_stats()
    income = await db.get_income_stars()
    await cb.message.edit_text(f"📊 <b>Статистика</b>\n\n👥 Всего: <b>{s['total_users']}</b>\n✅ Активных: <b>{s['active']}</b>\n⚪ Неактивных: <b>{s['inactive']}</b>\n🚫 Заблокированных: <b>{s['blocked']}</b>\n📱 Устройств: <b>{s['devices']}</b>\n📨 Обращений: <b>{s['tickets_open']}</b>\n⭐ Доход (Stars): <b>{income} ⭐</b>", reply_markup=kb.admin_menu())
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
    await cb.message.edit

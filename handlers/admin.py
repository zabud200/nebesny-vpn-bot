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
from backend.vpn_xray import VPNBackend  # <--- ИСПРАВЛЕНО ТУТ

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
    if not _guard(message):
        await message.answer("⛔ Нет доступа.")
        return
    await message.answer("🛠 <b>Админ-панель</b>", reply_markup=kb.admin_menu())


@router.callback_query(F.data == "adm:cancel")
async def adm_cancel(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    await cb.message.edit_text("🛠 <b>Админ-панель</b>", reply_markup=kb.admin_menu())
    await cb.answer()


# ---------- Stats ----------
@router.callback_query(F.data == "adm:stats")
async def adm_stats(cb: CallbackQuery):
    if not _guard(cb):
        await cb.answer("Нет доступа", show_alert=True)
        return
    s = await db.get_stats()
    income = await db.get_income_stars()
    await cb.message.edit_text(
        "📊 <b>Статистика</b>\n\n"
        f"👥 Всего пользователей: <b>{s['total_users']}</b>\n"
        f"✅ Активных: <b>{s['active']}</b>\n"
        f"⚪ Неактивных: <b>{s['inactive']}</b>\n"
        f"🚫 Заблокированных: <b>{s['blocked']}</b>\n"
        f"📱 Устройств: <b>{s['devices']}</b>\n"
        f"📨 Открытых обращений: <b>{s['tickets_open']}</b>\n"
        f"⭐ Доход (Stars): <b>{income} ⭐</b>",
        reply_markup=kb.admin_menu(),
    )
    await cb.answer()


# ---------- Servers ----------
@router.callback_query(F.data == "adm:servers")
async def adm_servers(cb: CallbackQuery):
    if not _guard(cb):
        return
    st = await vpn.server_status()
    await cb.message.edit_text(
        "🔌 <b>VPN-серверы</b>\n\n"
        f"🌍 {st['name']} — <b>{st['status']}</b>\n\n"
        "Добавление новых серверов — в следующей версии.",
        reply_markup=kb.admin_menu(),
    )
    await cb.answer()


# ---------- Users (search) ----------
@router.callback_query(F.data == "adm:users")
async def adm_users(cb: CallbackQuery, state: FSMContext):
    if not _guard(cb):
        return
    users = await db.get_all_users()
    await cb.message.edit_text(
        f"👥 <b>Пользователи</b>\n\nВсего: <b>{len(users)}</b>\n\n"
        "Отправьте Telegram ID, чтобы открыть карточку.",
        reply_markup=kb.cancel_kb(),
    )
    await state.set_state(AdminStates.devices_user_id)
    await cb.answer()


# ---------- Grant ----------
@router.callback_query(F.data == "adm:grant")
async def adm_grant(cb: CallbackQuery, state: FSMContext):
    if not _guard(cb):
        return
    await state.set_state(AdminStates.grant_user_id)
    await cb.message.edit_text(
        "🎟 <b>Выдать доступ</b>\n\nОтправьте Telegram ID пользователя:",
        reply_markup=kb.cancel_kb(),
    )
    await cb.answer()


@router.message(AdminStates.grant_user_id)
async def grant_get_id(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    try:
        tg_id = int(message.text.strip())
    except Exception:
        await message.answer("Неверный ID. Попробуйте снова.")
        return
    u = await db.get_user(tg_id)
    if not u:
        await message.answer("Пользователь не найден. Он должен сначала нажать /start.")
        return
    await state.update_data(target=tg_id)
    await state.set_state(None)
    await message.answer(
        f"👤 Пользователь: <b>{esc(u['first_name'])}</b> (<code>{tg_id}</code>)\n\n"
        "Выберите срок доступа:",
        reply_markup=kb.grant_days_kb(),
    )


@router.callback_query(F.data.startswith("adm:days:"))
async def grant_days(cb: CallbackQuery, state: FSMContext):
    if not _guard(cb):
        return
    days = int(cb.data.split(":")[2])
    await state.update_data(days=days)
    await cb.message.edit_text(
        f"📅 Срок: <b>{days} дн.</b>\n\nВыберите количество устройств:",
        reply_markup=kb.grant_devs_kb(),
    )
    await cb.answer()


@router.callback_query(F.data.startswith("adm:devs:"))
async def grant_devs(cb: CallbackQuery, state: FSMContext):
    if not _guard(cb):
        return
    n = int(cb.data.split(":")[2])
    data = await state.get_data()
    tg_id = data.get("target")
    days = data.get("days")
    if not tg_id or not days:
        await cb.answer("Сессия истекла", show_alert=True)
        return

    await db.grant_access(tg_id, days, n, sub_name=f"Выдан админом")
    await state.clear()

    await cb.message.edit_text(
        f"✅ Доступ выдан пользователю <code>{tg_id}</code>\n"
        f"📅 {days} дн., 📱 {n} устройств.",
        reply_markup=kb.admin_menu(),
    )
    await cb.answer("Готово")

    try:
        await cb.bot.send_message(
            tg_id,
            f"🎉 <b>Вам выдан доступ к Небесному VPN!</b>\n\n"
            f"📅 Срок: {days} дн.\n"
            f"📱 Устройств: {n}\n"
            f"🌍 Сервер: {vpn.SERVER_NAME}\n\n"
            f"Откройте «🔌 Подключить VPN», чтобы получить ключ.",
            reply_markup=kb.main_menu(),
        )
    except Exception:
        pass


# ---------- Block / Unblock ----------
@router.callback_query(F.data == "adm:block")
async def adm_block(cb: CallbackQuery, state: FSMContext):
    if not _guard(cb):
        return
    await state.set_state(AdminStates.block_user_id)
    await cb.message.edit_text("🚫 Введите Telegram ID для блокировки:", reply_markup=kb.cancel_kb())
    await cb.answer()


@router.message(AdminStates.block_user_id)
async def block_do(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    try:
        tg_id = int(message.text.strip())
    except Exception:
        await message.answer("Неверный ID.")
        return
    u = await db.get_user(tg_id)
    if not u:
        await message.answer("Пользователь не найден.")
        return
    await db.set_user_status(tg_id, "blocked")
    await state.clear()
    await message.answer(f"🚫 Пользователь <code>{tg_id}</code> заблокирован.", reply_markup=kb.admin_menu())
    try:
        await message.bot.send_message(tg_id, "🚫 Ваш доступ к Небесному VPN заблокирован. Обратитесь в поддержку.")
    except Exception:
        pass


@router.callback_query(F.data == "adm:unblock")
async def adm_unblock(cb: CallbackQuery, state: FSMContext):
    if not _guard(cb):
        return
    await state.set_state(AdminStates.unblock_user_id)
    await cb.message.edit_text("🔓 Введите Telegram ID для разблокировки:", reply_markup=kb.cancel_kb())
    await cb.answer()


@router.message(AdminStates.unblock_user_id)
async def unblock_do(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    try:
        tg_id = int(message.text.strip())
    except Exception:
        await message.answer("Неверный ID.")
        return
    u = await db.get_user(tg_id)
    if not u:
        await message.answer("Пользователь не найден.")
        return
    await db.set_user_status(tg_id, "inactive")
    await state.clear()
    await message.answer(f"🔓 Пользователь <code>{tg_id}</code> разблокирован.", reply_markup=kb.admin_menu())
    try:
        await message.bot.send_message(tg_id, "✅ Ваш аккаунт разблокирован.")
    except Exception:
        pass


# ---------- Devices management ----------
@router.callback_query(F.data == "adm:devices")
async def adm_devices(cb: CallbackQuery, state: FSMContext):
    if not _guard(cb):
        return
    await state.set_state(AdminStates.devices_user_id)
    await cb.message.edit_text(
        "📱 Введите Telegram ID пользователя, чтобы посмотреть его устройства:",
        reply_markup=kb.cancel_kb(),
    )
    await cb.answer()


@router.message(AdminStates.devices_user_id)
async def devices_lookup(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    try:
        tg_id = int(message.text.strip())
    except Exception:
        await message.answer("Неверный ID.")
        return
    u = await db.get_user(tg_id)
    if not u:
        await message.answer("Пользователь не найден.")
        return
    devices = await db.get_devices(tg_id)
    await state.clear()
    text = (
        f"👤 <b>{esc(u['first_name'])}</b> (<code>{tg_id}</code>)\n"
        f"⚡ Статус: {u['status']}\n"
        f"🗓 Доступ до: {fmt_date(u['access_until'])}\n"
        f"⭐ Баланс: {u.get('stars_balance', 0)}\n"
        f"📱 Устройств: {len(devices)} / {u['max_devices']}\n\n"
    )
    for d in devices:
        text += f"• {d['name']} ({d['type']})\n"
    if not devices:
        text += "Устройств нет."
    await message.answer(text, reply_markup=kb.admin_menu())


# ---------- Tickets ----------
@router.callback_query(F.data == "adm:tickets")
async def adm_tickets(cb: CallbackQuery):
    if not _guard(cb):
        return
    tickets = await db.get_open_tickets()
    if not tickets:
        await cb.message.edit_text(
            "📨 <b>Обращения</b>\n\nОткрытых обращений нет.",
            reply_markup=kb.admin_menu(),
        )
        await cb.answer()
        return
    text = "📨 <b>Открытые обращения</b>\n\n"
    for t in tickets[:10]:
        text += f"#{t['id']} — {t['category']} — <code>{t['user_id']}</code>\n"
    text += "\nИспользуйте кнопки в уведомлении, чтобы ответить."
    await cb.message.edit_text(text, reply_markup=kb.admin_menu())
    await cb.answer()


@router.callback_query(F.data.startswith("adm:ticket_reply:"))
async def ticket_reply_start(cb: CallbackQuery, state: FSMContext):
    if not _guard(cb):
        return
    tid = int(cb.data.split(":")[2])
    await state.update_data(ticket_id=tid)
    await state.set_state(AdminStates.ticket_reply)
    await cb.message.edit_text(
        f"✏️ Введите ответ на обращение <b>#{tid}</b>:",
        reply_markup=kb.cancel_kb(),
    )
    await cb.answer()


@router.message(AdminStates.ticket_reply)
async def ticket_reply_send(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    data = await state.get_data()
    tid = data.get("ticket_id")
    text = message.text or ""
    t = await db.get_ticket(tid)
    if not t:
        await message.answer("Обращение не найдено.")
        await state.clear()
        return
    await db.reply_ticket(tid, text)
    await state.clear()
    await message.answer(f"✅ Ответ отправлен по обращению #{tid}.", reply_markup=kb.admin_menu())
    try:
        await message.bot.send_message(
            t["user_id"],
            f"📩 <b>Ответ поддержки по обращению #{tid}</b>\n\n{esc(text)}",
        )
    except Exception:
        pass


@router.callback_query(F.data.startswith("adm:ticket_close:"))
async def ticket_close(cb: CallbackQuery):
    if not _guard(cb):
        return
    tid = int(cb.data.split(":")[2])
    await db.reply_ticket(tid, "(закрыто без ответа)")
    await cb.message.edit_text("✅ Обращение закрыто.", reply_markup=kb.admin_menu())
    await cb.answer()


# ---------- Broadcast ----------
@router.callback_query(F.data == "adm:broadcast")
async def adm_broadcast(cb: CallbackQuery, state: FSMContext):
    if not _guard(cb):
        return
    await state.set_state(AdminStates.broadcast_text)
    await cb.message.edit_text(
        "📢 <b>Рассылка</b>\n\nОтправьте текст сообщения.\n"
        "Поддерживается HTML-разметка Telegram.",
        reply_markup=kb.cancel_kb(),
    )
    await cb.answer()


@router.message(AdminStates.broadcast_text)
async def broadcast_text(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    await state.update_data(text=message.html_text or message.text)
    await message.answer(
        f"👁 <b>Предпросмотр</b>\n\n{message.html_text}\n\n"
        "Кому отправить?",
        reply_markup=kb.broadcast_groups_kb(),
    )


@router.callback_query(F.data.startswith("adm:bc:"))
async def broadcast_group(cb: CallbackQuery, state: FSMContext):
    if not _guard(cb):
        return
    group = cb.data.split(":")[2]
    data = await state.get_data()
    text = data.get("text")
    if not text:
        await cb.answer("Сессия истекла", show_alert=True)
        return

    users = await db.get_all_users()
    if group == "active":
        users = [u for u in users if u["status"] == "active"]
    elif group == "blocked":
        users = [u for u in users if u["status"] == "blocked"]

    await cb.message.edit_text(f"📢 Отправка на <b>{len(users)}</b> пользователей...")
    await cb.answer()

    sent = 0
    for u in users:
        try:
            await cb.bot.send_message(u["telegram_id"], text)
            sent += 1
            await asyncio.sleep(0.05)
        except Exception:
            pass

    await state.clear()
    await cb.message.edit_text(
        f"✅ Рассылка завершена.\nОтправлено: <b>{sent}</b> / {len(users)}",
        reply_markup=kb.admin_menu(),
    )


# ---------- Settings ----------
@router.callback_query(F.data == "adm:settings")
async def adm_settings(cb: CallbackQuery):
    if not _guard(cb):
        return
    await cb.message.edit_text(
        "⚙️ <b>Настройки</b>\n\n"
        f"👑 Владелец: <code>{OWNER_ID}</code>\n"
        "💳 Платёжная система: Telegram Stars (XTR)\n"
        "🌍 Сервер: Нидерланды (XRay) 🇳🇱\n"
        "🔐 Секреты хранятся в .env\n\n"
        "Расширенные настройки — в следующей версии.",
        reply_markup=kb.admin_menu(),
    )
    await cb.answer()

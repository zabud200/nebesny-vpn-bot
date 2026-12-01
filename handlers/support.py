from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery

from config import ADMIN_IDS, OWNER_ID
from database import db
from keyboards import kb
from utils.helpers import esc

router = Router()

CATEGORY_LABELS = {
    "question": "❓ Вопрос",
    "connection": "🔌 Проблема с подключением",
    "account": "👤 Проблема с аккаунтом",
    "other": "💬 Другой вопрос",
}


class SupportStates(StatesGroup):
    waiting_message = State()


@router.callback_query(F.data == "support")
async def support_menu(cb: CallbackQuery):
    await cb.message.edit_text(
        "🆘 <b>Поддержка</b>\n\nВыберите тему обращения:",
        reply_markup=kb.support_menu(),
    )
    await cb.answer()


@router.callback_query(F.data.startswith("sup:"))
async def support_start(cb: CallbackQuery, state: FSMContext):
    category = cb.data.split(":")[1]
    await state.update_data(category=category)
    await state.set_state(SupportStates.waiting_message)
    await cb.message.edit_text(
        f"{CATEGORY_LABELS.get(category, category)}\n\n"
        "✏️ Опишите ваш вопрос одним сообщением.\n"
        "Мы передадим его в поддержку.",
        reply_markup=kb.back_to_menu(),
    )
    await cb.answer()


@router.message(SupportStates.waiting_message)
async def support_message(message: Message, state: FSMContext):
    data = await state.get_data()
    category = data.get("category", "other")
    text = message.text or ""

    if len(text) < 3:
        await message.answer("Сообщение слишком короткое. Опишите проблему подробнее.")
        return

    tid = await db.create_ticket(message.from_user.id, category, text)
    await state.clear()

    await message.answer(
        f"✅ Обращение <b>#{tid}</b> принято.\n"
        "Мы свяжемся с вами в ближайшее время.",
        reply_markup=kb.back_to_menu(),
    )

    admin_text = (
        f"📨 <b>Новое обращение #{tid}</b>\n"
        f"👤 От: {esc(message.from_user.first_name)} (@{message.from_user.username or '—'})\n"
        f"🆔 ID: <code>{message.from_user.id}</code>\n"
        f"📂 Категория: {CATEGORY_LABELS.get(category, category)}\n\n"
        f"💬 {esc(text)}"
    )
    for admin_id in set([OWNER_ID, *ADMIN_IDS]):
        if not admin_id:
            continue
        try:
            await message.bot.send_message(admin_id, admin_text, reply_markup=kb.ticket_kb(tid))
        except Exception:
            pass

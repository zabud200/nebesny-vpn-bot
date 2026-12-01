from aiogram import Router, F
from aiogram.types import (
    CallbackQuery, Message, PreCheckoutQuery, LabeledPrice,
)

from config import is_admin
from database import db
from keyboards import kb

router = Router()


@router.callback_query(F.data == "buy_subscription")
async def show_plans(cb: CallbackQuery):
    u = await db.get_user(cb.from_user.id)
    await cb.message.edit_text(
        "💳 <b>Покупка подписки</b>\n\n"
        "Выберите подходящий тариф.\n"
        "Оплата проходит через Telegram Stars ⭐ —\n"
        "внутреннюю валюту Telegram.\n\n"
        "🚀 Доступ активируется автоматически.",
        reply_markup=kb.subscription_plans_kb(u),
    )
    await cb.answer()


@router.callback_query(F.data.startswith("buy:"))
async def choose_plan(cb: CallbackQuery):
    plan_key = cb.data.split(":")[1]
    if plan_key not in kb.PLANS:
        await cb.answer("Тариф не найден", show_alert=True)
        return

    name, base_price, days, devs, desc = kb.PLANS[plan_key]
    u = await db.get_user(cb.from_user.id)

    # Скидка по реферальной программе (не для пробного)
    discount = 0
    if u.get("referrer_id") and u.get("referral_bonus_paid") == 0 and plan_key != "trial":
        discount = kb.REFERRAL_DISCOUNT

    final_price = max(0, base_price - discount)

    # Достаточно ли бонусных звезд на балансе?
    if plan_key != "trial" and u.get("stars_balance", 0) >= final_price:
        await cb.message.edit_text(
            f"📦 <b>Тариф «{name}»</b>\n\n"
            f"📅 Срок: <b>{days} дн.</b>\n"
            f"📱 Устройств: <b>{devs}</b>\n"
            f"📝 {desc}\n\n"
            f"💰 Стоимость: <b>{final_price} ⭐</b>\n\n"
            f"✅ У вас достаточно бонусных звезд на балансе ({u['stars_balance']} ⭐).\n"
            "Вы можете оплатить ими!",
            reply_markup=kb.pay_kb(plan_key, final_price, days, devs),
        )
        await cb.answer()
        return

    text = (
        f"📦 <b>Тариф «{name}»</b>\n\n"
        f"📅 Срок: <b>{days} дн.</b>\n"
        f"📱 Устройств: <b>{devs}</b>\n"
        f"📝 {desc}\n\n"
    )
    if discount > 0:
        text += f"🎁 <b>Ваша скидка за приглашение:</b> -{discount} ⭐\n"
    text += f"💰 <b>К оплате:</b> <b>{final_price} ⭐</b>"

    await cb.message.edit_text(
        text,
        reply_markup=kb.pay_kb(plan_key, final_price, days, devs),
    )
    await cb.answer()


@router.callback_query(F.data.startswith("pay_free:"))
async def process_free(cb: CallbackQuery):
    plan_key = cb.data.split(":")[1]
    if plan_key not in kb.PLANS:
        await cb.answer("Тариф не найден", show_alert=True)
        return

    name, price, days, devs, desc = kb.PLANS[plan_key]
    u = await db.get_user(cb.from_user.id)

    # 1) Пробный
    if plan_key == "trial":
        if u.get("trial_used", 0):
            await cb.answer("Пробный период уже использован", show_alert=True)
            return
        await db.grant_access(cb.from_user.id, days, devs, sub_name=name, is_trial=True)

    # 2) Оплата бонусным балансом
    else:
        discount = kb.REFERRAL_DISCOUNT if (u.get("referrer_id") and u.get("referral_bonus_paid") == 0) else 0
        final_price = max(0, price - discount)

        if u.get("stars_balance", 0) < final_price:
            await cb.answer("Недостаточно звезд на балансе", show_alert=True)
            return

        await db.deduct_stars(cb.from_user.id, final_price)
        await db.grant_access(cb.from_user.id, days, devs, sub_name=name)

        if u.get("referrer_id") and u.get("referral_bonus_paid") == 0:
            await db.mark_referral_paid(cb.from_user.id)
            await process_referrer_bonus(cb.bot, u["referrer_id"], cb.from_user.id)

    await cb.message.edit_text(
        f"✅ <b>Успешно активировано!</b>\n\n"
        f"📦 Тариф: {name}\n"
        f"📅 Срок: {days} дней\n"
        f"📱 Устройств: {devs}\n\n"
        "Откройте «🔌 Подключить VPN», чтобы получить ключ.",
        reply_markup=kb.back_to_menu(),
    )
    await cb.answer("Готово ✅")


@router.callback_query(F.data.startswith("pay_stars:"))
async def send_invoice(cb: CallbackQuery):
    _, plan_key, final_price_s = cb.data.split(":")
    final_price = int(final_price_s)

    if plan_key not in kb.PLANS:
        await cb.answer("Тариф не найден", show_alert=True)
        return

    name, _, days, devs, _ = kb.PLANS[plan_key]

    await cb.message.answer_invoice(
        title=f"Небесный VPN — {name} ({days} дн.)",
        description=f"Доступ к VPN на {days} дней, до {devs} устройств.",
        payload=f"pay:{plan_key}:{final_price}",
        provider_token="",   # Для Stars — пустая строка
        currency="XTR",      # Telegram Stars
        prices=[LabeledPrice(label=f"VPN {name} на {days} дней", amount=final_price)],
        start_parameter="nebesny-vpn",
    )
    await cb.answer()


@router.pre_checkout_query()
async def pre_checkout(q: PreCheckoutQuery):
    await q.answer(ok=True)


@router.message(F.successful_payment)
async def payment_success(message: Message):
    sp = message.successful_payment
    try:
        _, plan_key, final_price_s = sp.invoice_payload.split(":")
        final_price = int(final_price_s)
        name, _, days, devs, _ = kb.PLANS[plan_key]
    except Exception:
        await message.answer(
            "⚠️ Оплата получена, но произошла ошибка разбора данных.\n"
            "Напишите в поддержку — мы активируем доступ вручную."
        )
        return

    tg_id = message.from_user.id
    await db.grant_access(tg_id, days, devs, sub_name=name)
    await db.add_payment(tg_id, final_price, days, devs, sp.telegram_payment_charge_id)

    u = await db.get_user(tg_id)
    if u.get("referrer_id") and u.get("referral_bonus_paid") == 0:
        await db.mark_referral_paid(tg_id)
        await process_referrer_bonus(message.bot, u["referrer_id"], tg_id)

    await message.answer(
        f"✅ <b>Оплата прошла успешно!</b>\n\n"
        f"📦 Тариф: {name}\n"
        f"📅 Срок: {days} дней\n"
        f"📱 Устройств: {devs}\n"
        f"💰 Оплачено: {final_price} ⭐\n\n"
        "Откройте «🔌 Подключить VPN», чтобы получить ключ.",
        reply_markup=kb.main_menu(is_admin(tg_id)),
    )


async def process_referrer_bonus(bot, referrer_id: int, friend_id: int):
    """Начисляет бонус пригласившему: +30 ⭐ на баланс."""
    bonus = 30
    await db.add_stars(referrer_id, bonus)

    try:
        friend = await db.get_user(friend_id)
        friend_name = friend.get("first_name") or "Пользователь"
        await bot.send_message(
            referrer_id,
            f"🎉 <b>Вам начислен бонус!</b>\n\n"
            f"Ваш друг <b>{friend_name}</b> оплатил подписку.\n"
            f"Вам зачислено <b>+{bonus} ⭐</b> на баланс.\n"
            f"Потратить их можно в разделе «💳 Моя подписка».",
        )
    except Exception:
        pass

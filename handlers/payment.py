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
    await cb.message.edit_text(
        "💳 <b>Покупка подписки</b>\n\n"
        "Выберите срок доступа.\n"
        "Оплата проходит через Telegram Stars ⭐ —\n"
        "внутреннюю валюту Telegram, купить её можно прямо в приложении.\n\n"
        "🚀 После оплаты доступ активируется автоматически.",
        reply_markup=kb.subscription_plans_kb(),
    )
    await cb.answer()


@router.callback_query(F.data.startswith("buy:"))
async def choose_plan(cb: CallbackQuery):
    days = int(cb.data.split(":")[1])
    stars = kb.PLAN_PRICES.get(days, 1)
    devices = kb.PLAN_DEVICES.get(days, 1)
    label = kb.PLAN_LABELS.get(days, f"{days} дн.")

    await cb.message.edit_text(
        f"📦 <b>Тариф «Стандарт»</b>\n\n"
        f"📅 Срок: <b>{label}</b>\n"
        f"📱 Устройств: <b>{devices}</b>\n"
        f"💰 Стоимость: <b>{stars} ⭐</b>\n\n"
        "Нажмите «Оплатить», чтобы перейти к оплате.",
        reply_markup=kb.pay_kb(days, stars, devices),
    )
    await cb.answer()


@router.callback_query(F.data.startswith("pay:"))
async def send_invoice(cb: CallbackQuery):
    _, days_s, stars_s, devices_s = cb.data.split(":")
    days, stars, devices = int(days_s), int(stars_s), int(devices_s)

    await cb.message.answer_invoice(
        title=f"Небесный VPN — {days} дней",
        description=f"Доступ к VPN на {days} дней, до {devices} устройств.",
        payload=f"sub:{days}:{devices}:{stars}",
        provider_token="",
        currency="XTR",
        prices=[LabeledPrice(label=f"VPN на {days} дней", amount=stars)],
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
        prefix, days_s, devices_s, stars_s = sp.invoice_payload.split(":")
        assert prefix == "sub"
        days, devices, stars = int(days_s), int(devices_s), int(stars_s)
    except Exception:
        await message.answer(
            "⚠️ Оплата получена, но произошла ошибка разбора данных.\n"
            "Напишите в поддержку — мы активируем доступ вручную."
        )
        return

    tg_id = message.from_user.id
    u = await db.get_user(tg_id)
    if not u:
        await db.create_user(tg_id, message.from_user.username, message.from_user.first_name)

    await db.grant_access(tg_id, days, devices, sub_name=f"Стандарт ({days} дн.)")
    await db.add_payment(tg_id, stars, days, devices, sp.telegram_payment_charge_id)

    await message.answer(
        f"✅ <b>Оплата прошла успешно!</b>\n\n"
        f"📦 Тариф: Стандарт\n"
        f"📅 Срок: {days} дней\n"
        f"📱 Устройств: {devices}\n"
        f"💰 Оплачено: {stars} ⭐\n\n"
        "Откройте «🔌 Подключить VPN», чтобы получить ключ.",
        reply_markup=kb.main_menu(is_admin(tg_id)),
    )

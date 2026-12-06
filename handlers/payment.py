from aiogram import Router, F
from aiogram.types import CallbackQuery, Message, PreCheckoutQuery, LabeledPrice
import aiohttp
from config import is_admin, ADMIN_IDS, OWNER_ID, CRYPTO_BOT_TOKEN
from database import db
from keyboards import kb

router = Router()

@router.callback_query(F.data == "buy_subscription")
async def show_plans(cb: CallbackQuery):
    u = await db.get_user(cb.from_user.id)
    await cb.message.edit_text("💳 <b>Покупка подписки</b>\n\nВыберите тариф:", reply_markup=kb.subscription_plans_kb(u))
    await cb.answer()

@router.callback_query(F.data.startswith("buy:"))
async def choose_plan(cb: CallbackQuery):
    plan_key = cb.data.split(":")[1]
    if plan_key not in kb.PLANS: return
    name, base_price, days, devs, desc = kb.PLANS[plan_key]
    u = await db.get_user(cb.from_user.id)
    
    discount = kb.REFERRAL_DISCOUNT if (u.get("referrer_id") and u.get("referral_bonus_paid") == 0 and plan_key != "trial") else 0
    final_price = max(0, base_price - discount)

    # Если хватает бонусных звезд
    if plan_key != "trial" and u.get("stars_balance", 0) >= final_price:
        await cb.message.edit_text(f"📦 <b>Тариф «{name}»</b>\n\n💰 Стоимость: <b>{final_price} ⭐</b>\n\n✅ У вас достаточно бонусных звезд на балансе ({u['stars_balance']} ⭐).", reply_markup=kb.payment_method_kb(plan_key, final_price))
        await cb.answer()
        return

    text = f"📦 <b>Тариф «{name}»</b>\n\n📅 Срок: <b>{days} дн.</b>\n📱 Устройств: <b>{devs}</b>\n📝 {desc}\n\n"
    if discount > 0: text += f"🎁 <b>Скидка по рефералке:</b> -{discount} ⭐\n"
    text += f"💰 <b>К оплате:</b> <b>{final_price} ⭐</b>"
    
    await cb.message.edit_text(text, reply_markup=kb.payment_method_kb(plan_key, final_price))
    await cb.answer()

async def notify_admins_payment(bot, user_msg, plan_name, days, price_str):
    text = (
        f"💰 <b>НОВАЯ ОПЛАТА!</b>\n\n"
        f"👤 Пользователь: {user_msg.from_user.first_name} (@{user_msg.from_user.username or '—'})\n"
        f"🆔 ID: <code>{user_msg.from_user.id}</code>\n"
        f"📦 Тариф: <b>{plan_name}</b> ({days} дн.)\n"
        f"💵 Оплачено: <b>{price_str}</b>"
    )
    for admin_id in set([OWNER_ID, *ADMIN_IDS]):
        try: await bot.send_message(admin_id, text)
        except: pass

@router.callback_query(F.data.startswith("pay_free:"))
async def process_free(cb: CallbackQuery):
    plan_key = cb.data.split(":")[1]
    name, price, days, devs, desc = kb.PLANS[plan_key]
    u = await db.get_user(cb.from_user.id)
    
    if plan_key == "trial":
        if u.get("trial_used", 0):
            await cb.answer("Пробный период уже использован", show_alert=True)
            return
        await db.grant_access(cb.from_user.id, days, devs, sub_name=name, is_trial=True)
    else:
        discount = kb.REFERRAL_DISCOUNT if (u.get("referrer_id") and u.get("referral_bonus_paid") == 0) else 0
        final_price = max(0, price - discount)
        if u.get("stars_balance", 0) < final_price: return
        await db.deduct_stars(cb.from_user.id, final_price)
        await db.grant_access(cb.from_user.id, days, devs, sub_name=name)
        if u.get("referrer_id") and u.get("referral_bonus_paid") == 0:
            await db.mark_referral_paid(cb.from_user.id)
            await db.add_stars(u["referrer_id"], 30)
            try: await cb.bot.send_message(u["referrer_id"], f"🎉 <b>Бонус!</b> Ваш друг оплатил подписку. Вам +30 ⭐")
            except: pass

    await cb.message.edit_text(f"✅ <b>Успешно активировано!</b>\n\n📦 Тариф: {name}\n📅 Срок: {days} дней\n📱 Устройств: {devs}\n\nОткройте «🔌 Подключить VPN».", reply_markup=kb.back_to_menu())
    await cb.answer("Готово ✅")

@router.callback_query(F.data.startswith("pay_stars:"))
async def send_invoice(cb: CallbackQuery):
    _, plan_key, final_price_s = cb.data.split(":")
    final_price = int(final_price_s)
    name, _, days, devs, _ = kb.PLANS[plan_key]
    await cb.message.answer_invoice(title=f"Небесный VPN — {name}", description=f"Доступ на {days} дней.", payload=f"pay:{plan_key}:{final_price}", provider_token="", currency="XTR", prices=[LabeledPrice(label=f"VPN на {days} дней", amount=final_price)])
    await cb.answer()

@router.pre_checkout_query()
async def pre_checkout(q: PreCheckoutQuery): await q.answer(ok=True)

@router.message(F.successful_payment)
async def payment_success(message: Message):
    sp = message.successful_payment
    _, plan_key, final_price_s = sp.invoice_payload.split(":")
    final_price = int(final_price_s)
    name, _, days, devs, _ = kb.PLANS[plan_key]
    
    await db.grant_access(message.from_user.id, days, devs, sub_name=name)
    await db.add_payment(message.from_user.id, final_price, days, devs, sp.telegram_payment_charge_id)
    
    u = await db.get_user(message.from_user.id)
    if u.get("referrer_id") and u.get("referral_bonus_paid") == 0:
        await db.mark_referral_paid(message.from_user.id)
        await db.add_stars(u["referrer_id"], 30)
    
    await notify_admins_payment(message.bot, message, name, days, f"{final_price} Stars")
    await message.answer(f"✅ <b>Оплата прошла!</b>\n\n📦 Тариф: {name}\n📅 Срок: {days} дней\n\nОткройте «🔌 Подключить VPN».", reply_markup=kb.main_menu(is_admin(message.from_user.id)))

# --- КРИПТА (CryptoBot) ---
@router.callback_query(F.data.startswith("pay_crypto:"))
async def send_crypto_invoice(cb: CallbackQuery):
    _, plan_key, final_price_s = cb.data.split(":")
    # Переводим звезды в рубли (примерно 1.5р за звезду) и в USDT (по курсу ~90р)
    # Это заглушка, реальный курс нужно брать через API
    stars = int(final_price_s)
    usdt_amount = round((stars * 1.5) / 90, 2)
    
    # В реальности здесь должен быть запрос к API CryptoBot, но мы выдадим ссылку на оплату
    # Пока токен не вставлен, бот выдаст ссылку на твой кошелек
    text = (
        f"🪙 <b>Оплата криптовалютой (USDT TRC-20)</b>\n\n"
        f"К оплате: <b>{usdt_amount} USDT</b>\n\n"
        f"Переведите точную сумму на кошелек:\n<code>UQBP54i6SvPd6F1XB589RDN9dJanV9gIg6beH5TQLjA32grC</code>\n\n"
        f"⚠️ <b>ВНИМАНИЕ:</b> После перевода отправьте чек в раздел «🆘 Поддержка», и админ активирует подписку вручную."
    )
    await cb.message.edit_text(text, reply_markup=kb.back_to_menu(), disable_web_page_preview=True)
    await cb.answer()

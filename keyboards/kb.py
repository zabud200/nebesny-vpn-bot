from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

PLANS = {
    # ТУТ ИЗМЕНЕНО: Пробный период теперь 7 дней
    "trial":      ("Пробный",  0,   7,  1, "Ограниченный тестовый доступ"),
    "start_30":   ("Старт",    69,  30, 1, "Базовый доступ"),
    "start_90":   ("Старт",    179, 90, 1, "Базовый доступ"),
    "comfort_30": ("Комфорт",  119, 30, 3, "Приоритетная поддержка"),
    "comfort_90": ("Комфорт",  309, 90, 3, "Приоритетная поддержка"),
    "prime_30":   ("Прайм",    169, 30, 5, "Все серверы · Выбор сервера"),
    "prime_90":   ("Прайм",    449, 90, 5, "Все серверы · Выбор сервера"),
}
REFERRAL_DISCOUNT = 15

def main_menu(is_admin: bool = False) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="🔌 Подключить VPN", callback_data="connect")
    b.button(text="👤 Мой аккаунт", callback_data="account")
    b.button(text="📱 Мои устройства", callback_data="devices")
    b.button(text="💳 Моя подписка", callback_data="subscription")
    b.button(text="🎁 Пригласить друга", callback_data="referral_menu")
    b.button(text="🎟 Промокоды", callback_data="promo_menu")
    b.button(text="📖 Инструкция", callback_data="instructions")
    b.button(text="🆘 Поддержка", callback_data="support")
    b.button(text="ℹ️ О сервисе", callback_data="about")
    if is_admin: b.button(text="🛠 Админ-панель", callback_data="admin_panel")
    b.adjust(2, 2, 2, 2, 1, 1)
    return b.as_markup()

def back_to_menu() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="⬅️ В меню", callback_data="menu")
    return b.as_markup()

def device_types() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="📱 iPhone", callback_data="connect_type:iphone")
    b.button(text="🤖 Android", callback_data="connect_type:android")
    b.button(text="💻 Windows", callback_data="connect_type:windows")
    b.button(text="🖥 macOS", callback_data="connect_type:macos")
    b.button(text="⬅️ В меню", callback_data="menu")
    b.adjust(2, 2, 1)
    return b.as_markup()

def devices_list(devices: list) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for d in devices: b.button(text=f"❌ {d['name']}", callback_data=f"device_del:{d['id']}")
    b.button(text="➕ Добавить устройство", callback_data="connect")
    b.button(text="⬅️ В меню", callback_data="menu")
    b.adjust(1)
    return b.as_markup()

def instructions_menu() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="📱 iPhone", callback_data="instr:iphone")
    b.button(text="🤖 Android", callback_data="instr:android")
    b.button(text="💻 Windows", callback_data="instr:windows")
    b.button(text="🖥 macOS", callback_data="instr:macos")
    b.button(text="❗ Не работает", callback_data="instr:help")
    b.button(text="⬅️ В меню", callback_data="menu")
    b.adjust(2, 2, 1, 1)
    return b.as_markup()

def support_menu() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="❓ Задать вопрос", callback_data="sup:question")
    b.button(text="🔌 Проблемы с подключением", callback_data="sup:connection")
    b.button(text="👤 Проблемы с аккаунтом", callback_data="sup:account")
    b.button(text="💬 Другой вопрос", callback_data="sup:other")
    b.button(text="⬅️ В меню", callback_data="menu")
    b.adjust(1)
    return b.as_markup()

def subscription_plans_kb(user_data: dict) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    trial_used = user_data.get("trial_used", 0)
    has_discount = bool(user_data.get("referrer_id")) and user_data.get("referral_bonus_paid") == 0
    if not trial_used: b.button(text="🎁 Пробный · 7 дней · 1 устр. — Бесплатно", callback_data="buy:trial")
    for key, (name, price, days, devs, desc) in PLANS.items():
        if key == "trial": continue
        if has_discount:
            final_price = max(0, price - REFERRAL_DISCOUNT)
            price_text = f"{final_price} ⭐ (скидка {REFERRAL_DISCOUNT})"
        else:
            price_text = f"{price} ⭐"
        b.button(text=f"{name} · {days} дн. · {devs} устр. — {price_text}", callback_data=f"buy:{key}")
    b.button(text="⬅️ В меню", callback_data="menu")
    b.adjust(1)
    return b.as_markup()

def payment_method_kb(plan_key: str, final_price: int) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    if final_price == 0:
        b.button(text="✅ Активировать бесплатно", callback_data=f"pay_free:{plan_key}")
    else:
        b.button(text=f"⭐ Оплатить {final_price} Stars", callback_data=f"pay_stars:{plan_key}:{final_price}")
        b.button(text="🪙 Оплатить Криптой (USDT)", callback_data=f"pay_crypto:{plan_key}:{final_price}")
    b.button(text="⬅️ Назад", callback_data="subscription")
    b.adjust(1)
    return b.as_markup()

def buy_btn() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="💳 Купить / сменить подписку", callback_data="buy_subscription")
    b.button(text="⬅️ В меню", callback_data="menu")
    b.adjust(1)
    return b.as_markup()

def referral_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="⬅️ В меню", callback_data="menu")
    return b.as_markup()

def promo_menu_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="🎟 Ввести промокод", callback_data="enter_promo")
    b.button(text="⬅️ В меню", callback_data="menu")
    b.adjust(1)
    return b.as_markup()

def admin_menu() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="👥 Пользователи", callback_data="adm:users")
    b.button(text="📈 Финансы", callback_data="adm:finance") # Убрано "Только владелец"
    b.button(text="🔌 VPN-серверы", callback_data="adm:servers")
    b.button(text="📊 Статистика", callback_data="adm:stats")
    b.button(text="🎟 Выдать доступ", callback_data="adm:grant")
    b.button(text="🚫 Заблокировать", callback_data="adm:block")
    b.button(text="🔓 Разблокировать", callback_data="adm:unblock")
    b.button(text="📱 Управление устройствами", callback_data="adm:devices")
    b.button(text="📢 Рассылка", callback_data="adm:broadcast")
    b.button(text="📨 Обращения", callback_data="adm:tickets")
    b.button(text="⚙️ Настройки", callback_data="adm:settings")
    b.button(text="⬅️ В меню", callback_data="menu")
    b.adjust(2, 1, 2, 2, 2, 1, 1, 1)
    return b.as_markup()

def cancel_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="❌ Отмена", callback_data="adm:cancel")
    return b.as_markup()

def grant_days_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for d in (3, 30, 90, 180, 365): b.button(text=f"{d} дн.", callback_data=f"adm:days:{d}")
    b.button(text="❌ Отмена", callback_data="adm:cancel")
    b.adjust(3, 2, 1)
    return b.as_markup()

def grant_devs_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for n in (1, 2, 3, 5): b.button(text=f"{n} устройств(а)", callback_data=f"adm:devs:{n}")
    b.button(text="❌ Отмена", callback_data="adm:cancel")
    b.adjust(4, 1)
    return b.as_markup()

def broadcast_groups_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="👥 Всем", callback_data="adm:bc:all")
    b.button(text="✅ Активным", callback_data="adm:bc:active")
    b.button(text="🚫 Заблокированным", callback_data="adm:bc:blocked")
    b.button(text="❌ Отмена", callback_data="adm:cancel")
    b.adjust(3, 1)
    return b.as_markup()

def ticket_kb(tid: int) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="✏️ Ответить", callback_data=f"adm:ticket_reply:{tid}")
    b.button(text="✅ Закрыть", callback_data=f"adm:ticket_close:{tid}")
    b.adjust(2)
    return b.as_markup()

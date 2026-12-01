from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder


def main_menu(is_admin: bool = False) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="🔌 Подключить VPN", callback_data="connect")
    b.button(text="👤 Мой аккаунт", callback_data="account")
    b.button(text="📱 Мои устройства", callback_data="devices")
    b.button(text="💳 Моя подписка", callback_data="subscription")
    b.button(text="📖 Инструкция", callback_data="instructions")
    b.button(text="🆘 Поддержка", callback_data="support")
    b.button(text="ℹ️ О сервисе", callback_data="about")
    if is_admin:
        b.button(text="🛠 Админ-панель", callback_data="admin_panel")
    b.adjust(2, 2, 2, 1)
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
    for d in devices:
        b.button(text=f"❌ {d['name']}", callback_data=f"device_del:{d['id']}")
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


# ---------- Admin ----------
def admin_menu() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="👥 Пользователи", callback_data="adm:users")
    b.button(text="🔌 VPN-серверы", callback_data="adm:servers")
    b.button(text="📊 Статистика", callback_data="adm:stats")
    b.button(text="🎟 Выдать доступ", callback_data="adm:grant")
    b.button(text="🚫 Заблокировать", callback_data="adm:block")
    b.button(text="🔓 Разблокировать", callback_data="adm:unblock")
    b.button(text="📱 Управление устройствами", callback_data="adm:devices")
    b.button(text="📢 Рассылка", callback_data="adm:broadcast")
    b.button(text="📨 Обращения", callback_data="adm:tickets")
    b.button(text="⚙️ Настройки", callback_data="adm:settings")
    b.adjust(2, 2, 2, 2, 1, 1)
    return b.as_markup()


def cancel_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="❌ Отмена", callback_data="adm:cancel")
    return b.as_markup()


def grant_days_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for d in (7, 30, 90, 180, 365):
        b.button(text=f"{d} дн.", callback_data=f"adm:days:{d}")
    b.button(text="❌ Отмена", callback_data="adm:cancel")
    b.adjust(3, 2, 1)
    return b.as_markup()


def grant_devs_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for n in (1, 2, 3, 5):
        b.button(text=f"{n} устройств(а)", callback_data=f"adm:devs:{n}")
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


def confirm_kb(prefix: str) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="✅ Отправить", callback_data=f"{prefix}:yes")
    b.button(text="❌ Отмена", callback_data="adm:cancel")
    return b.as_markup()


def ticket_kb(tid: int) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="✏️ Ответить", callback_data=f"adm:ticket_reply:{tid}")
    b.button(text="✅ Закрыть", callback_data=f"adm:ticket_close:{tid}")
    b.button(text="⬅️ Назад", callback_data="adm:tickets")
    b.adjust(2, 1)
    return b.as_markup()

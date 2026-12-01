from datetime import datetime


def is_active(user: dict | None) -> bool:
    if not user:
        return False
    if user.get("status") != "active":
        return False
    until = user.get("access_until")
    if not until:
        return False
    try:
        return datetime.fromisoformat(until) > datetime.now()
    except Exception:
        return False


def days_left(user: dict | None) -> int:
    if not user or not user.get("access_until"):
        return 0
    try:
        delta = datetime.fromisoformat(user["access_until"]) - datetime.now()
        return max(0, delta.days)
    except Exception:
        return 0


def fmt_date(iso: str | None) -> str:
    if not iso:
        return "—"
    try:
        return datetime.fromisoformat(iso).strftime("%d.%m.%Y")
    except Exception:
        return iso


def esc(text: str | None) -> str:
    if text is None:
        return ""
    return (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


INSTRUCTIONS = {
    "iphone": (
        "<b>iPhone / iPad</b>\n"
        "1. Установите приложение <b>Streisand</b> из App Store.\n"
        "2. Откройте → «+» → «Add from Clipboard».\n"
        "3. Вставьте ключ из сообщения выше.\n"
        "4. Нажмите на сервер и включите подключение."
    ),
    "android": (
        "<b>Android</b>\n"
        "1. Установите <b>v2rayNG</b> из Google Play.\n"
        "2. Откройте → «+» → «Импорт из буфера обмена».\n"
        "3. Вставьте ключ.\n"
        "4. Нажмите на сервер → «Подключиться»."
    ),
    "windows": (
        "<b>Windows</b>\n"
        "1. Скачайте <b>v2rayN</b> с GitHub.\n"
        "2. Откройте → «Servers» → «Import from clipboard».\n"
        "3. Активируйте сервер (Enter).\n"
        "4. В трее выберите режим «Auto» или «Global»."
    ),
    "macos": (
        "<b>macOS</b>\n"
        "1. Установите <b>V2Box</b> из App Store.\n"
        "2. Откройте → «+» → «Import from clipboard».\n"
        "3. Вставьте ключ.\n"
        "4. Нажмите «Connect»."
    ),
}

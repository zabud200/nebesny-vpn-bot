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
        "1. Установите приложение <b>AmneziaVPN</b> из App Store.\n"
        "2. Скачайте файл конфигурации выше и откройте его (нажмите «Поделиться» -> AmneziaVPN).\n"
        "3. Либо скопируйте текст ключа и в приложении нажмите «+» -> «Вставить из буфера обмена».\n"
        "4. Нажмите «Подключиться» и разрешите добавление VPN."
    ),
    "android": (
        "<b>Android</b>\n"
        "1. Установите приложение <b>AmneziaVPN</b> из Google Play.\n"
        "2. Скачайте файл конфигурации выше и откройте его (или нажмите «Поделиться» -> AmneziaVPN).\n"
        "3. Либо скопируйте текст ключа и в приложении нажмите «+» -> «Вставить из буфера обмена».\n"
        "4. Нажмите «Подключиться»."
    ),
    "windows": (
        "<b>Windows</b>\n"
        "1. Скачайте <b>AmneziaVPN</b> с официального сайта (amnezia.org).\n"
        "2. Установите и запустите.\n"
        "3. Скачайте файл конфигурации выше и откройте его.\n"
        "4. В приложении нажмите «Подключиться»."
    ),
    "macos": (
        "<b>macOS</b>\n"
        "1. Установите <b>AmneziaVPN</b> из App Store или с сайта.\n"
        "2. Скачайте файл конфигурации выше и откройте его.\n"
        "3. В приложении нажмите «Подключиться»."
    ),
}

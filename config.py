import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()

# Твои ID вшиты (Владелец и Совладелец)
OWNER_ID = 7564228003
ADMIN_IDS = [7791291434]

# Строка подключения к PostgreSQL (Supabase)
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
# Для локального теста
DB_PATH = os.getenv("DB_PATH", "vpn_bot.db")


def is_admin(user_id: int) -> bool:
    return user_id == OWNER_ID or user_id in ADMIN_IDS

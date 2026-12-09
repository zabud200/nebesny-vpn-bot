import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()

# РЕАЛЬНЫЙ ВЛАДЕЛЕЦ В КОДЕ - ТЫ (7564228003)
OWNER_ID = 7564228003
# ДРУГ В АДМИНАХ (7791291434)
ADMIN_IDS = [7791291434]

DB_PATH = os.getenv("DB_PATH", "vpn_bot.db")
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()

CRYPTO_BOT_TOKEN = "ВАШ_ТОКЕН_ОТ_CRYPTOBOT"
CRYPTO_WALLET = "UQBP54i6SvPd6F1XB589RDN9dJanV9gIg6beH5TQLjA32grC"

def is_admin(user_id: int) -> bool:
    # Оба ID имеют права администратора
    return user_id == OWNER_ID or user_id in ADMIN_IDS

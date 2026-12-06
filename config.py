import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
OWNER_ID = 7564228003
ADMIN_IDS = [7791291434]
DB_PATH = os.getenv("DB_PATH", "vpn_bot.db")
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()

# --- Настройки для CryptoBot ---
CRYPTO_BOT_TOKEN = "ВАШ_ТОКЕН_ОТ_CRYPTOBOT" # Пока пусто, заполним позже
CRYPTO_WALLET = "UQBP54i6SvPd6F1XB589RDN9dJanV9gIg6beH5TQLjA32grC"

def is_admin(user_id: int) -> bool:
    return user_id == OWNER_ID or user_id in ADMIN_IDS

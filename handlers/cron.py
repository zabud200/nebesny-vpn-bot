import asyncio
from datetime import datetime
from aiogram import Bot
from database import db
from backend.vpn_xray import VPNBackend

vpn = VPNBackend()

async def check_subscriptions(bot: Bot):
    while True:
        try:
            users = await db.get_all_users()
            now = datetime.now()
            for u in users:
                if u["status"] == "active" and u["access_until"]:
                    until = datetime.fromisoformat(u["access_until"])
                    if until < now:
                        # Подписка истекла
                        devices = await db.get_devices(u["telegram_id"])
                        for d in devices:
                            await vpn.revoke_device(d["config"]) # Удаляем с сервера
                            await db.delete_device(d["id"])      # Удаляем из БД
                        
                        await db.revoke_access(u["telegram_id"])
                        try:
                            await bot.send_message(u["telegram_id"], "⚠️ <b>Ваша подписка истекла.</b>\n\nДоступ к VPN приостановлен. Вы можете продлить подписку в разделе «💳 Моя подписка».", reply_markup=None)
                        except: pass
        except Exception as e:
            print(f"Ошибка в cron: {e}")
        
        await asyncio.sleep(3600) # Проверка раз в час

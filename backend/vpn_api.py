"""
Интеграция с VPN-инфраструктурой.
Сейчас — заглушка, возвращающая тестовый vless-ключ.
Для реальной работы замените методы на вызовы API панели (Marzban / 3x-ui / WireGuard).
"""
import uuid


class VPNBackend:
    SERVER_NAME = "Германия 🇩🇪"
    SERVER_HOST = "de1.nebesny-vpn.example"

    async def create_device_config(self, user_id: int, device_type: str, device_name: str) -> str:
        uid = uuid.uuid4()
        tag = f"NebesnyVPN-{user_id}-{device_type}"
        return (
            f"vless://{uid}@{self.SERVER_HOST}:443"
            f"?type=ws&security=tls&path=%2Fws#{tag}"
        )

    async def revoke_device(self, config: str) -> bool:
        return True

    async def server_status(self) -> dict:
        return {"name": self.SERVER_NAME, "status": "online"}

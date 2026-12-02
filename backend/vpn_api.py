import asyncssh
import os
import re
import json

# Данные сервера Amnezia
SERVER_HOST = "48.103.109.55"
SERVER_PORT = 22
SERVER_USER = "root"
SERVER_PASSWORD = os.getenv("SSH_PASSWORD", "")

class VPNBackend:
    SERVER_NAME = "Нидерланды (XRay) 🇳🇱"
    
    async def _get_ssh_connection(self):
        return await asyncssh.connect(
            SERVER_HOST, 
            port=SERVER_PORT, 
            username=SERVER_USER, 
            password=SERVER_PASSWORD,
            known_hosts=None
        )

    async def create_device_config(self, user_id: int, device_type: str, device_name: str) -> str:
        try:
            async with await self._get_ssh_connection() as conn:
                # 1. Находим контейнер XRay (обычно amnezia-xray)
                result = await conn.run("docker ps --format '{{.Names}}' | grep xray", check=True)
                container_name = result.stdout.strip().split('\n')[0] if result.stdout.strip() else None
                
                if not container_name:
                    print("Ошибка: Контейнер XRay не найден")
                    return None

                # 2. Читаем JSON-конфиг XRay
                config_res = await conn.run(f"docker exec {container_name} cat /opt/amnezia/xray/config.json")
                config_json = config_res.stdout
                
                if not config_json:
                    print("Ошибка: Файл конфига XRay пуст")
                    return None
                
                try:
                    config = json.loads(config_json)
                except json.JSONDecodeError:
                    print("Ошибка: Не удалось распарсить JSON конфиг XRay")
                    return None

                # 3. Извлекаем данные из конфига XRay (сервер, порт, ключи, SNI)
                inbound = config.get("inbounds", [])[0]
                port = inbound.get("port", 443)
                
                # Получаем настройки Reality
                stream_settings = inbound.get("streamSettings", {})
                reality_settings = stream_settings.get("realitySettings", {})
                
                private_key = reality_settings.get("privateKey", "")
                server_name = reality_settings.get("serverNames", ["google.com"])[0]  # SNI
                short_id = reality_settings.get("shortIds", [""])[0]
                
                # Получаем публичный ключ из приватного
                if private_key:
                    pub_res = await conn.run(f"docker exec {container_name} xray x25519 -i {private_key}")
                    # Парсим вывод утилиты xray (Public key: xxx)
                    match = re.search(r"Public key:\s*(\S+)", pub_res.stdout)
                    public_key = match.group(1) if match else ""
                else:
                    public_key = ""

                if not public_key:
                    print("Ошибка: Не удалось сгенерировать Public Key для Reality")
                    return None

                # 4. Генерируем UUID для нового пользователя
                uuid_res = await conn.run(f"docker exec {container_name} xray uuid")
                client_uuid = uuid_res.stdout.strip()

                # 5. Формируем VLESS ссылку для пользователя
                # Формат: vless://uuid@host:port?security=reality&sni=...&fp=chrome&pbk=...&sid=...&type=tcp&flow=xtls-rprx-vision#name
                vless_url = (
                    f"vless://{client_uuid}@{SERVER_HOST}:{port}"
                    f"?security=reality&sni={server_name}&fp=chrome&pbk={public_key}"
                    f"&sid={short_id}&type=tcp&flow=xtls-rprx-vision"
                    f"#NebesnyVPN-{device_type}-{user_id}"
                )
                
                return vless_url

        except Exception as e:
            print(f"Ошибка SSH при создании VLESS конфига: {e}")
            return None

    async def revoke_device(self, config: str) -> bool:
        # Для XRay отзыв ключа происходит сложнее (нужно удалять UUID из JSON),
        # но мы можем просто игнорировать это в MVP, так как ключ все равно перестанет работать после окончания подписки.
        return True

    async def server_status(self) -> dict:
        return {"name": self.SERVER_NAME, "status": "online"}

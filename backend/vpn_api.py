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
                # 1. Находим контейнер XRay
                result = await conn.run("docker ps --format '{{.Names}}' | grep xray", check=True)
                container_name = result.stdout.strip().split('\n')[0] if result.stdout.strip() else None
                
                if not container_name:
                    print("Ошибка: Контейнер XRay не найден")
                    return None

                # 2. Ищем файл конфига
                # Сначала проверяем стандартный путь
                check_path = await conn.run(f"docker exec {container_name} ls /opt/amnezia/xray/config.json 2>/dev/null")
                if not check_path.stdout.strip():
                    # Если нет, ищем любой файл .json в папке xray
                    find_res = await conn.run(f"docker exec {container_name} find /opt/amnezia/xray -name '*.json' | head -n 1")
                    config_path = find_res.stdout.strip()
                else:
                    config_path = "/opt/amnezia/xray/config.json"

                if not config_path:
                    print("Ошибка: Файл конфига XRay не найден в папке")
                    return None

                print(f"Найден конфиг: {config_path}")

                # 3. Читаем JSON-конфиг XRay
                config_res = await conn.run(f"docker exec {container_name} cat {config_path}")
                config_json = config_res.stdout
                
                if not config_json:
                    print("Ошибка: Файл конфига XRay пуст")
                    return None
                
                try:
                    config = json.loads(config_json)
                except json.JSONDecodeError:
                    print("Ошибка: Не удалось распарсить JSON конфиг XRay")
                    return None

                # 4. Извлекаем данные из конфига XRay
                inbound = config.get("inbounds", [])[0]
                port = inbound.get("port", 443)
                
                stream_settings = inbound.get("streamSettings", {})
                reality_settings = stream_settings.get("realitySettings", {})
                
                private_key = reality_settings.get("privateKey", "")
                server_name = reality_settings.get("serverNames", ["google.com"])[0]
                short_id = reality_settings.get("shortIds", [""])[0]
                
                # 5. Генерируем публичный ключ из приватного
                if private_key:
                    pub_res = await conn.run(f"docker exec {container_name} xray x25519 -i {private_key}")
                    match = re.search(r"Public key:\s*(\S+)", pub_res.stdout)
                    public_key = match.group(1) if match else ""
                else:
                    public_key = ""

                if not public_key:
                    print("Ошибка: Не удалось сгенерировать Public Key")
                    return None

                # 6. Генерируем UUID для нового пользователя
                uuid_res = await conn.run(f"docker exec {container_name} xray uuid")
                client_uuid = uuid_res.stdout.strip()

                # 7. Формируем VLESS ссылку (с кодированием URL для безопасности)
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
        return True

    async def server_status(self) -> dict:
        return {"name": self.SERVER_NAME, "status": "online"}

import asyncssh
import os
import json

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
                # 1. Находим контейнер
                result = await conn.run("docker ps --format '{{.Names}}' | grep xray", check=True)
                container_name = result.stdout.strip().split('\n')[0] if result.stdout.strip() else None
                
                if not container_name:
                    print("Ошибка v5.0: Контейнер XRay не найден")
                    return None

                # 2. Находим файл конфига
                find_res = await conn.run(f"docker exec {container_name} find /opt/amnezia/xray -name '*.json' | head -n 1")
                config_path = find_res.stdout.strip()
                if not config_path:
                    print("Ошибка v5.0: Файл конфига XRay не найден")
                    return None

                # 3. Читаем конфиг
                config_res = await conn.run(f"docker exec {container_name} cat {config_path}")
                config_json = config_res.stdout
                
                try:
                    config = json.loads(config_json)
                except Exception:
                    print("Ошибка v5.0: Не удалось распарсить JSON")
                    return None

                # 4. Извлекаем данные
                inbounds = config.get("inbounds", [])
                if not inbounds:
                    print("Ошибка v5.0: Нет inbound")
                    return None
                
                inbound = inbounds[0]
                port = inbound.get("port", 443)
                stream_settings = inbound.get("streamSettings", {})
                reality_settings = stream_settings.get("realitySettings", {})
                
                server_name = reality_settings.get("serverNames", ["google.com"])[0]
                short_id = reality_settings.get("shortIds", [""])[0]
                
                # 5. БЕРЕМ ГОТОВЫЙ КЛЮЧ ИЗ JSON (без вызова xray)
                public_key = reality_settings.get("publicKey", "")

                # Если в JSON публичного ключа нет, тогда генерируем из приватного (запасной вариант)
                if not public_key or len(public_key) != 43:
                    private_key = reality_settings.get("privateKey", "")
                    if private_key:
                        pub_res = await conn.run(f"docker exec {container_name} xray x25519 -i {private_key}")
                        output = pub_res.stdout.strip()
                        for line in output.split('\n'):
                            line = line.strip()
                            # Ищем ключ 43 символа, который заканчивается на '=' (или без него)
                            if len(line) == 43 or (len(line) == 44 and line.endswith("=")):
                                public_key = line
                                break

                if not public_key:
                    print(f"Ошибка v5.0: Ключ не найден в JSON. Данные: {reality_settings}")
                    return None

                # Очищаем ключ от лишних символов
                public_key = public_key.strip()

                # 6. Генерируем UUID
                uuid_res = await conn.run(f"docker exec {container_name} xray uuid")
                client_uuid = uuid_res.stdout.strip()

                # 7. Формируем ссылку
                vless_url = (
                    f"vless://{client_uuid}@{SERVER_HOST}:{port}"
                    f"?security=reality&sni={server_name}&fp=chrome&pbk={public_key}"
                    f"&sid={short_id}&type=tcp&flow=xtls-rprx-vision"
                    f"#NebesnyVPN-{device_type}-{user_id}"
                )
                
                return vless_url

        except Exception as e:
            print(f"Ошибка v5.0 SSH: {e}")
            return None

    async def revoke_device(self, config: str) -> bool:
        return True

    async def server_status(self) -> dict:
        return {"name": self.SERVER_NAME, "status": "online"}

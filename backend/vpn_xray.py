import asyncssh
import os
import json

SERVER_HOST = "48.103.109.55"
SERVER_PORT = 22  # SSH-порт для управления сервером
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
                    print("Ошибка v9.0: Контейнер XRay не найден")
                    return None

                # 2. Находим файл конфига
                find_res = await conn.run(f"docker exec {container_name} find /opt/amnezia/xray -name '*.json' | head -n 1")
                config_path = find_res.stdout.strip()
                if not config_path:
                    print("Ошибка v9.0: Файл конфига XRay не найден")
                    return None

                # 3. Читаем JSON-конфиг
                config_res = await conn.run(f"docker exec {container_name} cat {config_path}")
                config_json = config_res.stdout
                
                try:
                    config = json.loads(config_json)
                except Exception as e:
                    print(f"Ошибка v9.0: JSON битый. {e}")
                    return None

                # 4. Извлекаем настройки
                inbounds = config.get("inbounds", [])
                if not inbounds:
                    print("Ошибка v9.0: В JSON нет inbounds")
                    return None
                
                inbound = inbounds[0]
                port = inbound.get("port", 443)
                stream_settings = inbound.get("streamSettings", {})
                reality_settings = stream_settings.get("realitySettings", {})
                
                server_name = reality_settings.get("serverNames", ["google.com"])[0]
                short_id = reality_settings.get("shortIds", [""])[0]
                
                # 5. Получаем PublicKey (публичный ключ сервера Reality)
                public_key = reality_settings.get("publicKey", "")
                
                if not public_key:
                    private_key = reality_settings.get("privateKey", "")
                    if private_key:
                        pub_res = await conn.run(f"docker exec {container_name} xray x25519 -i {private_key}")
                        output = pub_res.stdout.strip()
                        for line in output.split('\n'):
                            line = line.strip()
                            if len(line) >= 43 and line.endswith("="):
                                public_key = line
                                break
                        if not public_key:
                            lines = output.split('\n')
                            if len(lines) >= 2:
                                public_key = lines[1].strip().split()[-1]

                if not public_key:
                    print(f"Ошибка v9.0: Ключ не найден. JSON: {json.dumps(reality_settings, indent=2)}")
                    return None

                public_key = public_key.replace("Public key:", "").strip()

                # 6. Генерируем UUID для нового пользователя
                uuid_res = await conn.run(f"docker exec {container_name} xray uuid")
                client_uuid = uuid_res.stdout.strip()

                # 7. Формируем ссылку для AmneziaVPN
                # Используем fp=firefox вместо chrome, так как chrome часто блокируется провайдерами
                # flow=xtls-rprx-vision-udp443 разрешает UDP-трафик на порт 443 (QUIC)
                vless_url = (
                    f"vless://{client_uuid}@{SERVER_HOST}:{port}"
                    f"?security=reality&sni={server_name}&fp=firefox&pbk={public_key}"
                    f"&sid={short_id}&type=tcp&flow=xtls-rprx-vision-udp443"
                    f"#NebesnyVPN-{device_type}-{user_id}"
                )
                
                return vless_url

        except Exception as e:
            print(f"Ошибка v9.0 SSH: {e}")
            return None

    async def revoke_device(self, config: str) -> bool:
        return True

    async def server_status(self) -> dict:
        return {"name": self.SERVER_NAME, "status": "online"}

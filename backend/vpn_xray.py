import asyncssh
import os
import json
import asyncio
import re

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
                result = await conn.run("docker ps --format '{{.Names}}' | grep xray", check=True)
                container_name = result.stdout.strip().split('\n')[0] if result.stdout.strip() else None
                if not container_name:
                    return None

                find_res = await conn.run(f"docker exec {container_name} find /opt/amnezia/xray -name '*.json' | head -n 1")
                config_path = find_res.stdout.strip()
                if not config_path:
                    return None

                config_res = await conn.run(f"docker exec {container_name} cat {config_path}")
                config_json = config_res.stdout
                
                try:
                    config = json.loads(config_json)
                except Exception:
                    return None

                inbound = config.get("inbounds", [])[0]
                port = inbound.get("port", 443)
                reality_settings = inbound.get("streamSettings", {}).get("realitySettings", {})
                
                server_name = reality_settings.get("serverNames", ["google.com"])[0]
                short_id = reality_settings.get("shortIds", [""])[0]
                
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
                    return None

                public_key = public_key.replace("Public key:", "").strip()

                uuid_res = await conn.run(f"docker exec {container_name} xray uuid")
                client_uuid = uuid_res.stdout.strip()

                settings = inbound.setdefault("settings", {})
                clients = settings.setdefault("clients", [])
                
                clients.append({
                    "id": client_uuid,
                    "flow": "xtls-rprx-vision"
                })

                updated_json = json.dumps(config, indent=4)
                await conn.run(f"docker exec -i {container_name} sh -c 'cat > {config_path}'", input=updated_json)
                await conn.run(f"docker restart {container_name}")
                await asyncio.sleep(3)

                vless_url = (
                    f"vless://{client_uuid}@{SERVER_HOST}:{port}"
                    f"?security=reality&sni={server_name}&fp=chrome&pbk={public_key}"
                    f"&sid={short_id}&type=tcp&flow=xtls-rprx-vision"
                    f"#NebesnyVPN-{device_type}-{user_id}"
                )
                return vless_url

        except Exception as e:
            print(f"Ошибка SSH: {e}")
            return None

    async def revoke_device(self, config: str) -> bool:
        try:
            # Извлекаем UUID из ссылки (vless://UUID@...)
            match = re.search(r"vless://([^@]+)@", config)
            if not match:
                return False
            uuid_to_remove = match.group(1)

            async with await self._get_ssh_connection() as conn:
                result = await conn.run("docker ps --format '{{.Names}}' | grep xray", check=True)
                container_name = result.stdout.strip().split('\n')[0]
                
                find_res = await conn.run(f"docker exec {container_name} find /opt/amnezia/xray -name '*.json' | head -n 1")
                config_path = find_res.stdout.strip()
                
                config_res = await conn.run(f"docker exec {container_name} cat {config_path}")
                config = json.loads(config_res.stdout)

                inbound = config.get("inbounds", [])[0]
                clients = inbound.get("settings", {}).get("clients", [])
                
                # Удаляем клиента с этим UUID
                new_clients = [c for c in clients if c.get("id") != uuid_to_remove]
                inbound["settings"]["clients"] = new_clients

                updated_json = json.dumps(config, indent=4)
                await conn.run(f"docker exec -i {container_name} sh -c 'cat > {config_path}'", input=updated_json)
                await conn.run(f"docker restart {container_name}")
                return True
        except Exception as e:
            print(f"Ошибка удаления: {e}")
            return False

    async def server_status(self) -> dict:
        return {"name": self.SERVER_NAME, "status": "online"}

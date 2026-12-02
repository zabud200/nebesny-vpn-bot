import asyncssh
import os
import re

# Данные сервера Amnezia
SERVER_HOST = "48.103.109.55"
SERVER_PORT = 22
SERVER_USER = "root"
SERVER_PASSWORD = os.getenv("SSH_PASSWORD", "")

class VPNBackend:
    SERVER_NAME = "Нидерланды (Amnezia) 🇳🇱"
    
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
                # 1. Находим имя контейнера
                result = await conn.run("docker ps --format '{{.Names}}' | grep amnezia", check=True)
                containers = result.stdout.strip().split('\n')
                container_name = next((c for c in containers if 'awg' in c or 'wg' in c), None)
                
                if not container_name:
                    raise Exception("Контейнер AmneziaWG не найден.")

                # 2. Определяем имя интерфейса (awg0 или wg0)
                iface_check = await conn.run(f"docker exec {container_name} ls /opt/amnezia/awg/awg0.conf 2>/dev/null && echo 'awg0' || echo 'wg0'")
                iface_name = iface_check.stdout.strip()
                if not iface_name:
                    iface_name = "awg0" # fallback

                # 3. Генерируем ключи для клиента
                priv_key_res = await conn.run(f"docker exec {container_name} wg genkey")
                private_key = priv_key_res.stdout.strip()
                
                pub_key_res = await conn.run(f"echo '{private_key}' | docker exec -i {container_name} wg pubkey")
                public_key = pub_key_res.stdout.strip()

                # 4. Читаем текущий конфиг
                config_res = await conn.run(f"docker exec {container_name} cat /opt/amnezia/awg/{iface_name}.conf")
                current_config = config_res.stdout
                
                # Ищем занятые IP
                used_ips = re.findall(r"AllowedIPs = 10\.8\.0\.(\d+)", current_config)
                used_ips = [int(ip) for ip in used_ips]
                
                # Находим свободный IP
                new_ip_octet = 2
                while new_ip_octet in used_ips:
                    new_ip_octet += 1
                
                client_ip = f"10.8.0.{new_ip_octet}"

                # 5. Получаем публичный ключ сервера (исправленная логика)
                server_pub_res = await conn.run(f"docker exec {container_name} wg show {iface_name} public-key")
                server_pub = server_pub_res.stdout.strip()
                
                # Проверка длины ключа (должно быть 44 символа)
                if not server_pub or len(server_pub) != 44:
                    # Пробуем альтернативный метод (из конфига)
                    match = re.search(r"PublicKey = (.*)", current_config)
                    if match:
                        server_pub = match.group(1).strip()
                
                if not server_pub or len(server_pub) != 44:
                    print(f"Ошибка: Получен некорректный публичный ключ сервера: '{server_pub}'")
                    return None

                # Собираем параметры обфускации (если они есть в конфиге)
                jc = re.search(r"Jc = (\d+)", current_config)
                jmin = re.search(r"Jmin = (\d+)", current_config)
                jmax = re.search(r"Jmax = (\d+)", current_config)
                s1 = re.search(r"S1 = (\d+)", current_config)
                s2 = re.search(r"S2 = (\d+)", current_config)
                h1 = re.search(r"H1 = (\d+)", current_config)
                h2 = re.search(r"H2 = (\d+)", current_config)
                h3 = re.search(r"H3 = (\d+)", current_config)
                h4 = re.search(r"H4 = (\d+)", current_config)

                # 6. Добавляем клиента на сервер
                peer_config = f"\n[Peer]\nPublicKey = {public_key}\nAllowedIPs = {client_ip}/32\n"
                await conn.run(f"echo '{peer_config}' >> /tmp/peer.conf")
                await conn.run(f"docker cp /tmp/peer.conf {container_name}:/opt/amnezia/awg/peer.conf")
                await conn.run(f"docker exec {container_name} sh -c 'cat /opt/amnezia/awg/peer.conf >> /opt/amnezia/awg/{iface_name}.conf'")
                
                # 7. Применяем конфиг
                await conn.run(f"docker exec {container_name} wg syncconf {iface_name} /opt/amnezia/awg/{iface_name}.conf")

                # 8. Формируем конфиг для пользователя
                user_config = f"""[Interface]
PrivateKey = {private_key}
Address = {client_ip}/32
DNS = 1.1.1.1, 8.8.8.8
"""
                if jc: user_config += f"Jc = {jc.group(1)}\n"
                if jmin: user_config += f"Jmin = {jmin.group(1)}\n"
                if jmax: user_config += f"Jmax = {jmax.group(1)}\n"
                if s1: user_config += f"S1 = {s1.group(1)}\n"
                if s2: user_config += f"S2 = {s2.group(1)}\n"
                if h1: user_config += f"H1 = {h1.group(1)}\n"
                if h2: user_config += f"H2 = {h2.group(1)}\n"
                if h3: user_config += f"H3 = {h3.group(1)}\n"
                if h4: user_config += f"H4 = {h4.group(1)}\n"

                user_config += f"""
[Peer]
PublicKey = {server_pub}
AllowedPIs = 0.0.0.0/0, ::/0
Endpoint = {SERVER_HOST}:51820
PersistentKeepalive = 25
"""
                # Исправляем опечатку в AllowedIPs (если была)
                user_config = user_config.replace("AllowedPIs", "AllowedIPs")
                return user_config

        except Exception as e:
            print(f"Ошибка SSH при создании конфига: {e}")
            return None

    async def revoke_device(self, config: str) -> bool:
        return True

    async def server_status(self) -> dict:
        return {"name": self.SERVER_NAME, "status": "online"}

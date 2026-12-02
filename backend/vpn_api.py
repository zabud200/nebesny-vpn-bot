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
                    print("Ошибка: Контейнер Amnezia не найден")
                    return None

                # 2. Сканируем папку, чтобы найти реальное имя конфига
                ls_res = await conn.run(f"docker exec {container_name} ls /opt/amnezia/awg/")
                files = ls_res.stdout.strip().split()
                conf_file = next((f for f in files if f.endswith('.conf')), None)
                
                if not conf_file:
                    print(f"Ошибка: Файл конфигурации не найден. Файлы: {files}")
                    return None

                iface_name = conf_file.replace('.conf', '')
                config_path = f"/opt/amnezia/awg/{conf_file}"

                # 3. Читаем текущий конфиг
                config_res = await conn.run(f"docker exec {container_name} cat {config_path}")
                current_config = config_res.stdout
                
                if not current_config:
                    print("Ошибка: Конфиг пустой")
                    return None

                # 4. Достаем PrivateKey сервера из конфига и генерируем из него PublicKey
                priv_match = re.search(r"PrivateKey\s*=\s*(.*)", current_config)
                if not priv_match:
                    print("Ошибка: Не удалось найти PrivateKey сервера в конфиге")
                    return None
                
                server_private_key = priv_match.group(1).strip()
                pub_res = await conn.run(f"echo '{server_private_key}' | docker exec -i {container_name} wg pubkey")
                server_pub = pub_res.stdout.strip()

                if not server_pub or len(server_pub) != 44:
                    print(f"Ошибка: Неверный публичный ключ сервера: '{server_pub}'")
                    return None

                # 5. Генерируем ключи для клиента
                client_priv_res = await conn.run(f"docker exec {container_name} wg genkey")
                client_private = client_priv_res.stdout.strip()
                
                client_pub_res = await conn.run(f"echo '{client_private}' | docker exec -i {container_name} wg pubkey")
                client_public = client_pub_res.stdout.strip()

                # 6. Ищем свободный IP
                used_ips = re.findall(r"AllowedIPs\s*=\s*10\.8\.0\.(\d+)", current_config)
                used_ips = [int(ip) for ip in used_ips]
                
                new_ip_octet = 2
                while new_ip_octet in used_ips:
                    new_ip_octet += 1
                
                client_ip = f"10.8.0.{new_ip_octet}"

                # 7. Собираем параметры обфускации
                jc = re.search(r"Jc\s*=\s*(\d+)", current_config)
                jmin = re.search(r"Jmin\s*=\s*(\d+)", current_config)
                jmax = re.search(r"Jmax\s*=\s*(\d+)", current_config)
                s1 = re.search(r"S1\s*=\s*(\d+)", current_config)
                s2 = re.search(r"S2\s*=\s*(\d+)", current_config)
                h1 = re.search(r"H1\s*=\s*(\d+)", current_config)
                h2 = re.search(r"H2\s*=\s*(\d+)", current_config)
                h3 = re.search(r"H3\s*=\s*(\d+)", current_config)
                h4 = re.search(r"H4\s*=\s*(\d+)", current_config)

                # 8. Добавляем клиента на сервер
                peer_config = f"\n[Peer]\nPublicKey = {client_public}\nAllowedIPs = {client_ip}/32\n"
                await conn.run(f"echo '{peer_config}' > /tmp/peer.conf")
                await conn.run(f"docker cp /tmp/peer.conf {container_name}:/opt/amnezia/awg/peer.conf")
                await conn.run(f"docker exec {container_name} sh -c 'cat /opt/amnezia/awg/peer.conf >> {config_path}'")
                
                # 9. Применяем конфиг
                await conn.run(f"docker exec {container_name} wg syncconf {iface_name} {config_path}")

                # 10. Формируем конфиг для пользователя
                user_config = f"""[Interface]
PrivateKey = {client_private}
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
AllowedIPs = 0.0.0.0/0, ::/0
Endpoint = {SERVER_HOST}:51820
PersistentKeepalive = 25
"""
                return user_config

        except Exception as e:
            print(f"Ошибка SSH при создании конфига: {e}")
            return None

    async def revoke_device(self, config: str) -> bool:
        return True

    async def server_status(self) -> dict:
        return {"name": self.SERVER_NAME, "status": "online"}

import socket
import threading
import json
import os
import time
import uuid
import struct
import zipfile
import tempfile
import shutil


def get_unique_path(base_path, is_folder=False):
    """Çakışan dosya/klasör adları için 'ad (1).ext' şeklinde benzersiz yol üretir."""
    if not os.path.exists(base_path):
        return base_path
    parent = os.path.dirname(base_path)
    name = os.path.basename(base_path)
    if is_folder:
        stem, ext = name, ""
    else:
        stem, ext = os.path.splitext(name)
    counter = 1
    while True:
        candidate = os.path.join(parent, f"{stem} ({counter}){ext}")
        if not os.path.exists(candidate):
            return candidate
        counter += 1


class NetworkManager:
    DISCOVERY_PORT = 55555
    TRANSFER_PORT = 55556
    BUFFER_SIZE = 1024 * 1024  # 1MB buffer for high speed
    HEARTBEAT_INTERVAL = 2
    TIMEOUT_LIMIT = 6

    def __init__(self, device_name, device_id=None, download_path=None):
        self.device_id = device_id or str(uuid.uuid4())[:8]
        self.device_name = device_name
        self.peers = {}  # {device_id: {'name': name, 'ip': ip, 'last_seen': time}}
        self.running = True
        self.download_path = download_path or os.path.join(
            os.path.expanduser("~"), "Downloads", "AG_DOSYA_SISTEMI"
        )
        if not os.path.exists(self.download_path):
            os.makedirs(self.download_path, exist_ok=True)

        self.active_transfers = {}  # {transfer_id: {'cancel': bool}}

    def get_my_ip(self):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(('8.8.8.8', 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except Exception:
            return socket.gethostbyname(socket.gethostname())

    @staticmethod
    def _send_json(sock, obj):
        payload = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        sock.sendall(struct.pack('>I', len(payload)) + payload)

    @staticmethod
    def _recv_exact(sock, n):
        buf = bytearray()
        while len(buf) < n:
            chunk = sock.recv(n - len(buf))
            if not chunk:
                return None
            buf.extend(chunk)
        return bytes(buf)

    @classmethod
    def _recv_json(cls, sock):
        header = cls._recv_exact(sock, 4)
        if not header:
            return None
        length = struct.unpack('>I', header)[0]
        if length > 10 * 1024 * 1024:
            raise ValueError("Metadata too large")
        payload = cls._recv_exact(sock, length)
        if not payload:
            return None
        return json.loads(payload.decode('utf-8'))

    @staticmethod
    def zip_folder(folder_path, temp_dir):
        """Klasörü geçici bir .zip arşivine sıkıştırır ve yolunu döndürür."""
        folder_name = os.path.basename(os.path.normpath(folder_path))
        zip_path = os.path.join(temp_dir, f"{uuid.uuid4().hex}_{folder_name}.zip")
        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
            for root, dirs, files in os.walk(folder_path):
                rel_root = os.path.relpath(root, folder_path)
                if not dirs and not files and rel_root != '.':
                    zf.write(root, rel_root)
                for file in files:
                    full_path = os.path.join(root, file)
                    rel_path = os.path.relpath(full_path, folder_path)
                    zf.write(full_path, rel_path)
        return zip_path

    @staticmethod
    def safe_extract_zip(zip_path, target_dir):
        """Zip arşivini path-traversal korumasıyla hedef klasöre çıkarır."""
        os.makedirs(target_dir, exist_ok=True)
        abs_target = os.path.abspath(target_dir)
        with zipfile.ZipFile(zip_path, 'r') as zf:
            for member in zf.infolist():
                member_path = os.path.abspath(os.path.join(abs_target, member.filename))
                if not member_path.startswith(abs_target + os.sep) and member_path != abs_target:
                    raise ValueError(f"Unsafe zip path: {member.filename}")
            zf.extractall(abs_target)

    def start_discovery(self, callback):
        def listen():
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(('', self.DISCOVERY_PORT))
            sock.settimeout(1)

            resp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

            while self.running:
                try:
                    data, addr = sock.recvfrom(2048)
                    msg = json.loads(data.decode('utf-8'))
                    if msg['id'] != self.device_id:
                        self.peers[msg['id']] = {
                            'name': msg['name'],
                            'ip': addr[0],
                            'last_seen': time.time()
                        }
                        callback(self.peers)

                        if msg.get('type') == 'heartbeat':
                            resp = json.dumps({
                                'id': self.device_id,
                                'name': self.device_name,
                                'type': 'response'
                            }, ensure_ascii=False)
                            resp_sock.sendto(resp.encode('utf-8'), (addr[0], self.DISCOVERY_PORT))
                except socket.timeout:
                    now = time.time()
                    to_remove = [
                        pid for pid, pdata in self.peers.items()
                        if now - pdata['last_seen'] > self.TIMEOUT_LIMIT
                    ]
                    if to_remove:
                        for pid in to_remove:
                            del self.peers[pid]
                        callback(self.peers)
                except Exception:
                    pass

        def broadcast():
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            while self.running:
                try:
                    msg = json.dumps({
                        'id': self.device_id,
                        'name': self.device_name,
                        'type': 'heartbeat'
                    }, ensure_ascii=False)
                    sock.sendto(msg.encode('utf-8'), ('<broadcast>', self.DISCOVERY_PORT))
                except Exception:
                    pass
                time.sleep(self.HEARTBEAT_INTERVAL)

        threading.Thread(target=listen, daemon=True).start()
        threading.Thread(target=broadcast, daemon=True).start()

    def send_batch(self, batch_id, target_ip, items, progress_callback, status_callback=None):
        """
        Birden fazla dosya ve/veya klasörü tek bir toplu onay oturumunda gönderir.
        items: [{'id': t_id, 'path': path, 'is_folder': bool, 'display_name': name}]
        """
        for item in items:
            self.active_transfers[item['id']] = {'cancel': False}

        temp_dir = tempfile.mkdtemp(prefix="agds_send_")
        prepared = []
        client_socket = None

        try:
            for item in items:
                t_id = item['id']
                if self.active_transfers.get(t_id, {}).get('cancel'):
                    if status_callback:
                        status_callback(t_id, "cancelled")
                    continue

                if item['is_folder']:
                    if status_callback:
                        status_callback(t_id, "zipping")
                    send_path = self.zip_folder(item['path'], temp_dir)
                    transfer_name = f"{item['display_name']}.zip"
                else:
                    send_path = item['path']
                    transfer_name = os.path.basename(send_path)

                file_size = os.path.getsize(send_path)
                prepared.append({
                    'id': t_id,
                    'send_path': send_path,
                    'name': transfer_name,
                    'display_name': item['display_name'],
                    'size': file_size,
                    'is_folder': item['is_folder']
                })

            if not prepared:
                return {}

            client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            client_socket.settimeout(120)
            client_socket.connect((target_ip, self.TRANSFER_PORT))

            metadata = {
                'type': 'batch',
                'batch_id': batch_id,
                'sender_id': self.device_id,
                'sender_name': self.device_name,
                'files': [
                    {
                        'id': p['id'],
                        'name': p['name'],
                        'display_name': p['display_name'],
                        'size': p['size'],
                        'is_folder': p['is_folder']
                    }
                    for p in prepared
                ]
            }
            self._send_json(client_socket, metadata)

            resp = self._recv_json(client_socket)
            if not resp or not resp.get('approved'):
                results = {}
                for p in prepared:
                    if status_callback:
                        status_callback(p['id'], "rejected")
                    results[p['id']] = "rejected"
                return results

            client_socket.settimeout(30)
            file_decisions = resp.get('files', {})
            results = {}

            for p in prepared:
                t_id = p['id']
                decision = file_decisions.get(t_id, {'action': 'accept', 'offset': 0})

                if decision.get('action') == 'skip':
                    if status_callback:
                        status_callback(t_id, "skipped")
                    results[t_id] = "skipped"
                    continue

                if self.active_transfers.get(t_id, {}).get('cancel'):
                    if status_callback:
                        status_callback(t_id, "cancelled")
                    results[t_id] = "cancelled"
                    # Bağlantıyı kapatarak kalan dosyaları da durdur
                    break

                offset = int(decision.get('offset', 0))
                file_size = p['size']
                if offset > file_size:
                    offset = 0

                if status_callback:
                    status_callback(t_id, "approved")

                sent_size = offset
                start_time = time.time()

                with open(p['send_path'], 'rb') as f:
                    if offset > 0:
                        f.seek(offset)
                    if file_size == 0 or offset >= file_size:
                        progress_callback(t_id, file_size, file_size, 0)
                    while sent_size < file_size:
                        if self.active_transfers.get(t_id, {}).get('cancel'):
                            results[t_id] = "cancelled"
                            if status_callback:
                                status_callback(t_id, "cancelled")
                            return results

                        data = f.read(self.BUFFER_SIZE)
                        if not data:
                            break
                        client_socket.sendall(data)
                        sent_size += len(data)

                        elapsed = time.time() - start_time
                        speed = (sent_size - offset) / elapsed if elapsed > 0 else 0
                        progress_callback(t_id, sent_size, file_size, speed)

                results[t_id] = "success"
                if status_callback:
                    status_callback(t_id, "success")

            return results
        except Exception as e:
            print(f"Send error: {e}")
            results = {}
            for p in prepared:
                t_id = p['id']
                if status_callback:
                    status_callback(t_id, str(e))
                results[t_id] = str(e)
            return results
        finally:
            if client_socket:
                try:
                    client_socket.close()
                except Exception:
                    pass
            shutil.rmtree(temp_dir, ignore_errors=True)

    def start_receiver(self, batch_request_callback, progress_callback, status_callback=None):
        def receive_loop():
            server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            server_sock.bind(('', self.TRANSFER_PORT))
            server_sock.listen(10)

            while self.running:
                try:
                    conn, addr = server_sock.accept()
                    threading.Thread(
                        target=self._handle_incoming_conn,
                        args=(conn, addr, batch_request_callback, progress_callback, status_callback),
                        daemon=True
                    ).start()
                except Exception:
                    pass

        threading.Thread(target=receive_loop, daemon=True).start()

    def _handle_incoming_conn(self, conn, addr, batch_request_callback, progress_callback, status_callback=None):
        try:
            conn.settimeout(120)
            metadata = self._recv_json(conn)
            if not metadata or metadata.get('type') != 'batch':
                conn.close()
                return

            batch_id = metadata['batch_id']
            sender_id = metadata.get('sender_id', '')
            sender_name = metadata.get('sender_name', addr[0])
            files_info = metadata.get('files', [])

            # batch_request_callback -> {'approved': bool, 'files': {t_id: {'action': 'accept'|'skip', 'save_path': str, 'part_path': str, 'offset': int}}}
            decision_plan = batch_request_callback(batch_id, addr[0], sender_id, sender_name, files_info)

            if not decision_plan or not decision_plan.get('approved'):
                self._send_json(conn, {'approved': False})
                conn.close()
                return

            client_decisions = {}
            file_plans = decision_plan.get('files', {})
            for f_info in files_info:
                t_id = f_info['id']
                plan = file_plans.get(t_id, {'action': 'skip', 'offset': 0})
                client_decisions[t_id] = {
                    'action': plan.get('action', 'skip'),
                    'offset': plan.get('offset', 0)
                }

            self._send_json(conn, {'approved': True, 'files': client_decisions})
            conn.settimeout(30)

            for f_info in files_info:
                t_id = f_info['id']
                plan = file_plans.get(t_id)
                if not plan or plan.get('action') == 'skip':
                    if status_callback:
                        status_callback(t_id, "skipped")
                    continue

                file_size = int(f_info['size'])
                display_name = f_info.get('display_name', f_info['name'])
                is_folder = bool(f_info.get('is_folder', False))
                save_path = plan['save_path']
                part_path = plan['part_path']
                offset = int(plan.get('offset', 0))

                os.makedirs(os.path.dirname(part_path), exist_ok=True)
                mode = 'ab' if offset > 0 and os.path.exists(part_path) else 'wb'
                if mode == 'wb':
                    offset = 0

                received_size = offset
                start_time = time.time()

                try:
                    with open(part_path, mode) as f:
                        if file_size == 0 or received_size >= file_size:
                            progress_callback(t_id, display_name, file_size, file_size, 0)
                        while received_size < file_size:
                            remaining = file_size - received_size
                            chunk = conn.recv(min(self.BUFFER_SIZE, remaining))
                            if not chunk:
                                raise ConnectionError("Bağlantı kesildi")
                            f.write(chunk)
                            received_size += len(chunk)

                            elapsed = time.time() - start_time
                            speed = (received_size - offset) / elapsed if elapsed > 0 else 0
                            progress_callback(t_id, display_name, received_size, file_size, speed)

                    if is_folder:
                        if os.path.exists(save_path):
                            shutil.rmtree(save_path, ignore_errors=True)
                        self.safe_extract_zip(part_path, save_path)
                        if os.path.exists(part_path):
                            os.remove(part_path)
                    else:
                        if os.path.exists(save_path):
                            os.remove(save_path)
                        os.replace(part_path, save_path)

                    if status_callback:
                        status_callback(t_id, "completed")
                except Exception as e:
                    print(f"Receive file error ({display_name}): {e}")
                    # Yarım kalan .part dosyasını devam edebilmek için koruyoruz
                    if status_callback:
                        status_callback(t_id, "error")
                    break

            conn.close()
        except Exception as e:
            print(f"Receive error: {e}")
            try:
                conn.close()
            except Exception:
                pass

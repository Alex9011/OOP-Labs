"""Обмін JSON-повідомленнями через TCP між окремими процесами."""
import json
import os
import queue
import socket
import struct
import threading
import time

HOST = '127.0.0.1'
BASE_PORT = int(os.environ.get('LAB6_BASE_PORT', '46062'))
if not 1024 <= BASE_PORT <= 65534:
    raise ValueError('LAB6_BASE_PORT має бути в межах 1024–65534.')
PORTS = {
    role: int(os.environ.get(f'LAB6_{role.upper()}_PORT', str(BASE_PORT + offset)))
    for offset, role in enumerate(('Object2', 'Object3'))
}
if any(not 1024 <= port <= 65535 for port in PORTS.values()):
    raise ValueError('TCP-порт має бути в межах 1024–65535.')
ROLES = tuple(PORTS)
PROTOCOL = 'lab6-tcp-1'
MAX_MESSAGE = 128 * 1024
DEFAULT_TIMEOUT = 12


class WorkerNotRunning(ConnectionError):
    pass


class WorkerAlreadyRunning(RuntimeError):
    pass


def server_socket():
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if os.name == 'nt':
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    except OSError:
        sock.close()
        raise
    return sock


def free_port(port=0):
    """Перевірити порт через bind; 0 означає вибір порту системою."""
    with server_socket() as sock:
        try:
            sock.bind((HOST, port))
        except OSError:
            return None
        return sock.getsockname()[1]


def recv_exact(conn, size):
    """TCP може передати повідомлення кількома частинами."""
    data = bytearray()
    while len(data) < size:
        chunk = conn.recv(size - len(data))
        if not chunk:
            raise ConnectionError('З’єднання закрито до кінця повідомлення.')
        data.extend(chunk)
    return bytes(data)


def send_message(conn, message):
    payload = json.dumps(message, ensure_ascii=False).encode('utf-8')
    if len(payload) > MAX_MESSAGE:
        raise ValueError('Повідомлення завелике.')
    conn.sendall(struct.pack('!I', len(payload)) + payload)


def receive_message(conn):
    size = struct.unpack('!I', recv_exact(conn, 4))[0]
    if not 0 < size <= MAX_MESSAGE:
        raise ValueError('Некоректна довжина повідомлення.')
    message = json.loads(recv_exact(conn, size).decode('utf-8'))
    if not isinstance(message, dict):
        raise ValueError('Потрібен JSON-об’єкт.')
    return message


def request(role, command, *, timeout=DEFAULT_TIMEOUT, **fields):
    """TCP-клієнт Lab6 надсилає команду й отримує відповідь."""
    address = (HOST, PORTS[role])
    try:
        conn = socket.create_connection(address, timeout=min(timeout, 1))
    except ConnectionRefusedError as error:
        raise WorkerNotRunning(f'{role} ще не працює на {HOST}:{PORTS[role]}.') from error
    except TimeoutError as error:
        raise TimeoutError(f'{role} ({command}): не вдалося підключитися до TCP {HOST}:{PORTS[role]}.') from error
    except OSError as error:
        raise RuntimeError(f'{role} ({command}), TCP {HOST}:{PORTS[role]}: {error}') from error
    try:
        with conn:
            conn.settimeout(timeout)
            send_message(conn, dict(protocol=PROTOCOL, role=role, command=command,
                                    expires=time.time() + timeout, **fields))
            # Клієнт першим завершує запис у TCP-з’єднання.
            conn.shutdown(socket.SHUT_WR)
            reply = receive_message(conn)
    except TimeoutError as error:
        raise TimeoutError(f'{role} ({command}): TCP {HOST}:{PORTS[role]} '
                           f'не відповів за {timeout} с.') from error
    except (OSError, ValueError) as error:
        raise RuntimeError(f'{role} ({command}), TCP {HOST}:{PORTS[role]}: {error}') from error

    if reply.get('protocol') != PROTOCOL or reply.get('role') != role:
        raise ValueError(f'На порту {PORTS[role]} відповіла інша програма.')
    if not reply.get('ok'):
        raise ValueError(f'{role} ({command}): {reply.get("error", "Помилка обробки")}')
    return reply


class Inbox:
    """TCP-сервер: мережеві потоки передають команди до головного потоку Tk."""

    def __init__(self, root, role, on_message, on_stop):
        self.root = root
        self.role = role
        self.on_message = on_message
        self.on_stop = on_stop
        self.messages = queue.Queue()
        self.stopped = threading.Event()
        self.exiting = threading.Event()
        self.listener = server_socket()
        try:
            self.listener.bind((HOST, PORTS[role]))
            self.listener.listen(8)
            self.listener.settimeout(0.25)
        except OSError:
            self.listener.close()
            try:
                request(role, 'PING', timeout=1)
            except (OSError, RuntimeError, ValueError):
                raise OSError(f'Не вдалося відкрити TCP-порт {PORTS[role]}. '
                              'Перевірте, чи він вільний.') from None
            raise WorkerAlreadyRunning(f'{role} вже запущено.') from None

        threading.Thread(target=self.serve, daemon=True).start()
        self.poll_id = root.after(25, self.dispatch)

    def serve(self):
        while not self.stopped.is_set():
            try:
                conn, _ = self.listener.accept()
            except TimeoutError:
                continue
            except OSError:
                break
            threading.Thread(target=self.handle_connection, args=(conn,),
                             daemon=True).start()

    def handle_connection(self, conn):
        reply = {}
        with conn:
            conn.settimeout(3)
            try:
                message = receive_message(conn)
                if (message.get('protocol'), message.get('role')) != (PROTOCOL, self.role):
                    raise ValueError('Невідповідний протокол або отримувач.')
                expires = message.get('expires')
                if not isinstance(expires, (int, float)):
                    raise ValueError('Некоректний час очікування.')
                remaining = min(DEFAULT_TIMEOUT, expires - time.time())
                if not remaining > 0:
                    raise ValueError('Час очікування команди минув.')
                answer = queue.Queue(maxsize=1)
                self.messages.put((message, answer))
                reply = answer.get(timeout=remaining)
            except queue.Empty:
                reply = {'ok': False, 'error': 'Час очікування обробника вичерпано.'}
            except (OSError, ValueError) as error:
                reply = {'ok': False, 'error': str(error)}
            try:
                send_message(conn, dict(protocol=PROTOCOL, role=self.role, **reply))
            except (OSError, ValueError):
                pass
        if reply.get('state') == 'STOPPING':
            self.exiting.set()

    def dispatch(self):
        if self.exiting.is_set():
            self.on_stop()
            return
        try:
            message, answer = self.messages.get_nowait()
        except queue.Empty:
            pass
        else:
            try:
                command = message['command']
                if time.time() > message['expires']:
                    raise ValueError('Час очікування команди минув.')
                if command == 'PING':
                    result = {'pid': os.getpid()}
                elif command == 'EXIT':
                    result = {'state': 'STOPPING'}
                else:
                    result = self.on_message(command, message)
                answer.put({'ok': True, **result})
            except Exception as error:
                answer.put({'ok': False, 'error': str(error)})
        if not self.stopped.is_set():
            self.poll_id = self.root.after(25, self.dispatch)

    def close(self):
        if not self.stopped.is_set():
            self.stopped.set()
            self.root.after_cancel(self.poll_id)
            self.listener.close()

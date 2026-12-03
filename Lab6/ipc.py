"""Локальні повідомлення JSON через тимчасові файли."""
import errno
import getpass
import json
import os
import shutil
import sys
import time
from hashlib import sha256
from pathlib import Path
from tempfile import gettempdir, mkdtemp

ROLES = ('Object2', 'Object3')
DEFAULT_TIMEOUT = 12


class WorkerNotRunning(RuntimeError):
    pass


class WorkerAlreadyRunning(RuntimeError):
    pass


def mailbox(role):
    if role not in ROLES:
        raise ValueError(f'Невідомий об’єкт: {role}.')
    entry = sys.executable if getattr(sys, 'frozen', False) else sys.argv[0]
    folder = os.path.normcase(str(Path(entry).resolve().parent))
    user = str(os.getuid()) if hasattr(os, 'getuid') else getpass.getuser()
    key = sha256(f'{user}|{folder}'.encode('utf-8')).hexdigest()[:24]
    path = Path(gettempdir()) / f'oop-lab6-{key}' / role
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    return path


def claim_lock(folder):
    """Повертає відкритий файл із блокуванням або None, якщо він зайнятий."""
    file = (folder / 'worker.lock').open('a+b')
    try:
        if file.tell() == 0:
            file.write(b'0')
            file.flush()
        file.seek(0)
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as error:
        file.close()
        if error.errno in (errno.EACCES, errno.EAGAIN):
            return None
        raise
    return file


def write_message(path, message):
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(message, ensure_ascii=False), encoding='utf-8')
    temp.replace(path)


def request(role, command, *, timeout=DEFAULT_TIMEOUT, **fields):
    folder = mailbox(role)
    lock = claim_lock(folder)
    if lock is not None:
        lock.close()
        raise WorkerNotRunning(f'{role} ще не запущено.')
    job = Path(mkdtemp(prefix='job-', dir=folder))
    try:
        write_message(job / 'request.json',
                      dict(command=command, expires=time.time() + timeout, **fields))
        until = time.monotonic() + timeout
        while time.monotonic() < until:
            try:
                reply = json.loads((job / 'reply.json').read_text(encoding='utf-8'))
            except FileNotFoundError:
                time.sleep(0.035)
                continue
            if not reply.get('ok'):
                raise ValueError(f'{role} ({command}): {reply["error"]}')
            return reply
        raise TimeoutError(f'{role} не підтвердив команду {command} за {timeout} с.')
    finally:
        shutil.rmtree(job, ignore_errors=True)


class Inbox:
    """Читає команди та обробляє їх у циклі подій Tk."""

    def __init__(self, root, role, on_message, on_stop):
        self.root = root
        self.role = role
        self.on_message = on_message
        self.on_stop = on_stop
        self.folder = mailbox(role)
        for _ in range(3):
            self.lock = claim_lock(self.folder)
            if self.lock is not None:
                break
            time.sleep(0.04)
        else:
            raise WorkerAlreadyRunning(f'{role} вже працює в окремому процесі.')
        self.poll_id = root.after(35, self.dispatch)

    def dispatch(self):
        for path in self.folder.glob('job-*/request.json'):
            self.handle_file(path)
        self.poll_id = self.root.after(35, self.dispatch)

    def handle_file(self, path):
        try:
            message = json.loads(path.read_text(encoding='utf-8'))
            path.unlink()
        except FileNotFoundError:
            return
        except (OSError, ValueError) as error:
            self.reply(path.parent, {'ok': False, 'error': str(error)})
            path.unlink(missing_ok=True)
            return
        if time.time() > message['expires']:
            return
        try:
            command = message['command']
            if command == 'PING':
                result = {'pid': os.getpid()}
            elif command == 'EXIT':
                result = {'state': 'STOPPING'}
                self.root.after(100, self.on_stop)
            else:
                result = self.on_message(command, message)
            reply = {'ok': True, **result}
        except Exception as error:
            reply = {'ok': False, 'error': str(error)}
        self.reply(path.parent, reply)

    def reply(self, folder, message):
        try:
            write_message(folder / 'reply.json', message)
        except FileNotFoundError:
            # Менеджер уже завершив очікування і прибрав папку запиту.
            pass

    def close(self):
        if self.lock is not None:
            self.root.after_cancel(self.poll_id)
            self.lock.close()
            self.lock = None

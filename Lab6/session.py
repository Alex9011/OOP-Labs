"""Пошук процесів та послідовність команд одного сеансу."""
import os
import subprocess
import sys
import time
from dataclasses import asdict
from pathlib import Path

from ipc import HOST, PORTS, ROLES, WorkerNotRunning, free_port, request
from points import validate_points


def program_command(role):
    if getattr(sys, 'frozen', False):
        return [str(Path(sys.executable).with_name(role + '.exe'))]
    entry = Path(sys.argv[0]).resolve()
    if entry.suffix == '.pyz':
        return [sys.executable, str(entry.with_name(role + '.pyz'))]
    return [sys.executable, str(Path(__file__).resolve().with_name(role + '.py'))]


class Session:
    def __init__(self, log):
        self.log = log
        self.children = {}

    def find_running(self, role):
        # PING виконуємо лише тоді, коли порт вже зайнятий.
        for timeout in (2, 5):
            try:
                return request(role, 'PING', timeout=timeout)
            except TimeoutError:
                continue
            except (OSError, RuntimeError, ValueError):
                break
        return None

    def choose_port(self, role):
        old = PORTS[role]
        port = free_port()
        if port is None:
            raise RuntimeError('ОС не надала вільний локальний TCP-порт.')
        PORTS[role] = port
        self.log(f'{role}: порт {old} недоступний → TCP {port}')

    def stop_child(self, role):
        child = self.children.pop(role, None)
        if child is not None:
            try:
                child.wait(timeout=1)
            except subprocess.TimeoutExpired:
                child.terminate()
                try:
                    child.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()

    def start_child(self, role, command):
        env = os.environ.copy()
        for name, port in PORTS.items():
            env[f'LAB6_{name.upper()}_PORT'] = str(port)
        child = subprocess.Popen(command, env=env)
        self.children[role] = child
        until = time.monotonic() + (25 if getattr(sys, 'frozen', False) else 12)
        error = None
        while time.monotonic() < until:
            try:
                current = request(role, 'PING', timeout=2)
            except (WorkerNotRunning, TimeoutError) as exc:
                error = exc
                if child.poll() is not None:
                    raise RuntimeError(f'{role} завершився з кодом {child.returncode}.') from exc
                time.sleep(0.09)
            else:
                self.log(f'TCP {PORTS[role]} · {role} · PID {current["pid"]} · запущено')
                return
        raise TimeoutError(f'{role}: запуск на TCP {HOST}:{PORTS[role]} не вдався. {error}')

    def connect(self, role):
        if free_port(PORTS[role]) is None:
            current = self.find_running(role)
            if current is not None:
                self.log(f'TCP {PORTS[role]} · {role} · PID {current["pid"]} · знайдено')
                return
            self.stop_child(role)
            self.choose_port(role)
        else:
            self.stop_child(role)
        command = program_command(role)
        if not Path(command[-1]).is_file():
            raise FileNotFoundError(
                f'Файл {Path(command[-1]).name} відсутній. Розпакуй весь архів в одну папку.')
        try:
            self.start_child(role, command)
        except (OSError, RuntimeError, ValueError):
            self.stop_child(role)
            self.choose_port(role)
            try:
                self.start_child(role, command)
            except Exception:
                self.stop_child(role)
                raise

    def run(self, params, geometries):
        values = asdict(params)
        for role, geometry in zip(ROLES, geometries):
            self.connect(role)
            request(role, 'LAYOUT', geometry=geometry)
        result = request('Object2', 'GENERATE', params=values)
        if result.get('state') != 'READY' or result.get('count') != params.nPoint:
            raise RuntimeError('Object2 не підтвердив готовність масиву.')
        points = validate_points(result['points'], params)
        self.log(f'Object2 → Lab6 · READY ({len(points)} точок, TCP)')
        self.log(f'Lab6 → Object3 · PLOT ({len(points)} точок, TCP)')
        plotted = request('Object3', 'PLOT', params=values, points=points)
        if plotted.get('state') != 'DRAWN' or plotted.get('count') != params.nPoint:
            raise RuntimeError('Object3 не підтвердив побудову графіка.')
        self.log(f'Object3 → Lab6 · DRAWN ({plotted["count"]} точок)')

    def close(self):
        for role in ROLES:
            try:
                if free_port(PORTS[role]) is not None:
                    self.stop_child(role)
                    continue
                request(role, 'PING', timeout=2)
                request(role, 'EXIT', timeout=3)
                until = time.monotonic() + 2
                while time.monotonic() < until:
                    time.sleep(0.11)
                    request(role, 'PING', timeout=2)
            except (OSError, RuntimeError, ValueError):
                pass
            self.stop_child(role)

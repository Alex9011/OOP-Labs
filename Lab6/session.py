"""Пошук процесів та послідовність команд одного сеансу."""
import subprocess
import sys
import time
from dataclasses import asdict
from pathlib import Path

from ipc import ROLES, WorkerNotRunning, request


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

    def connect(self, role):
        try:
            current = request(role, 'PING', timeout=2)
        except WorkerNotRunning:
            current = None
        if current is not None:
            self.log(f'{role} · PID {current["pid"]} · повторне використання')
            return
        command = program_command(role)
        if not Path(command[-1]).is_file():
            raise FileNotFoundError(
                f'Файл {Path(command[-1]).name} відсутній. Розпакуй весь архів в одну папку.')
        child = subprocess.Popen(command)
        self.children[role] = child
        until = time.monotonic() + 20
        while time.monotonic() < until:
            try:
                current = request(role, 'PING', timeout=2)
            except (WorkerNotRunning, TimeoutError):
                if child.poll() is not None:
                    raise RuntimeError(f'{role} завершився з кодом {child.returncode}.')
                time.sleep(0.09)
            else:
                self.log(f'{role} · PID {current["pid"]} · запущено')
                return
        raise TimeoutError(f'{role} не відповів на PING після запуску.')

    def run(self, params, geometries):
        values = asdict(params)
        for role, geometry in zip(ROLES, geometries):
            self.connect(role)
            request(role, 'LAYOUT', geometry=geometry)
        result = request('Object2', 'GENERATE', params=values)
        if result.get('state') != 'READY' or result.get('count') != params.nPoint:
            raise RuntimeError('Object2 не підтвердив готовність масиву.')
        self.log(f'Object2 → READY · {result["count"]} точок у clipboard')
        plotted = request('Object3', 'PLOT', params=values, checksum=result['checksum'])
        if plotted.get('state') != 'DRAWN' or plotted.get('count') != params.nPoint:
            raise RuntimeError('Object3 не підтвердив побудову графіка.')
        self.log(f'Object3 → DRAWN · графік із {plotted["count"]} точок')

    def close(self):
        for role in ROLES:
            try:
                request(role, 'PING', timeout=2)
                request(role, 'EXIT', timeout=3)
                until = time.monotonic() + 2
                while time.monotonic() < until:
                    time.sleep(0.11)
                    request(role, 'PING', timeout=2)
            except (WorkerNotRunning, OSError, ValueError):
                pass
            child = self.children.get(role)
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
        self.children.clear()

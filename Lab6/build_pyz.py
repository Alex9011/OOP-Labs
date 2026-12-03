"""Зібрати три окремі пакети Python із потрібними модулями."""
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from zipapp import create_archive

ROOT = Path(__file__).resolve().parent
PROGRAMS = {
    'Lab6': ('points', 'ipc', 'session'),
    'Object2': ('points', 'ipc', 'worker'),
    'Object3': ('points', 'ipc', 'worker'),
}

for program, modules in PROGRAMS.items():
    with TemporaryDirectory() as folder:
        source = Path(folder)
        for module in (program, *modules):
            copyfile(ROOT / f'{module}.py', source / f'{module}.py')
        create_archive(source, ROOT / f'{program}.pyz',
                       interpreter='/usr/bin/env python3',
                       main=f'{program}:main', compressed=True)

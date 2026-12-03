"""Життєвий цикл окремого вікна Object2 або Object3."""
import os
import tkinter as tk
from tkinter import messagebox, ttk

from ipc import Inbox, WorkerAlreadyRunning


class Worker:
    def __init__(self, root, role, title):
        self.root = root
        self.role = role
        root.title(f'{role} — {title}')
        root.geometry('520x410')
        root.protocol('WM_DELETE_WINDOW', self.close)
        self.body = ttk.Frame(root, padding=10)
        self.body.pack(fill='both', expand=True)
        ttk.Label(self.body, text=f'{role}  ·  PID {os.getpid()}',
                  font=('TkDefaultFont', 13, 'bold')).pack(anchor='w')
        self.status = tk.StringVar(value='Очікування команди від Lab6')
        ttk.Label(self.body, textvariable=self.status).pack(side='bottom', anchor='w',
                                                           pady=(7, 0))
        self.inbox = Inbox(root, role, self.handle, self.close)

    def handle(self, command, data):
        if command != 'LAYOUT':
            raise ValueError(f'Невідома команда {command}.')
        self.root.geometry(data['geometry'])
        self.root.deiconify()
        self.root.lift()
        return {}

    def close(self):
        self.inbox.close()
        self.root.destroy()


def run_worker(role, app_class):
    root = tk.Tk()
    try:
        app_class(root)
    except WorkerAlreadyRunning:
        root.destroy()
        return
    except OSError as error:
        messagebox.showerror(role, f'Не вдалося відкрити папку обміну: {error}',
                             parent=root)
        root.destroy()
        return
    root.mainloop()

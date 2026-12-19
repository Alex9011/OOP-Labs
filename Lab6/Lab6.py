"""Менеджер Lab6. Усі три програми мають окремі процеси."""
import os
import queue
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from tkinter import messagebox, ttk

from points import Parameters
from session import Session

FIELDS = (
    ('nPoint', '12'),
    ('xMin', '-20'),
    ('xMax', '30'),
    ('yMin', '-15'),
    ('yMax', '25'),
)


class ParametersDialog(tk.Toplevel):
    def __init__(self, owner, current, execute):
        super().__init__(owner)
        self.title('Параметри сеансу')
        self.transient(owner)
        self.resizable(False, False)
        self.execute = execute
        self.entries = {}
        frame = ttk.Frame(self, padding=16)
        frame.pack(fill='both')
        for row, (name, default) in enumerate(FIELDS):
            ttk.Label(frame, text=name).grid(row=row, column=0, sticky='w', pady=4)
            entry = ttk.Entry(frame, width=15)
            entry.grid(row=row, column=1, padx=(16, 0))
            entry.insert(0, getattr(current, name) if current else default)
            self.entries[name] = entry
        ttk.Button(frame, text='Виконати', command=self.confirm).grid(
            row=len(FIELDS), column=0, columnspan=2, sticky='ew', pady=(9, 0))
        self.bind('<Return>', self.confirm)
        self.bind('<Escape>', lambda event: self.destroy())
        self.grab_set()
        self.entries['nPoint'].focus_set()

    def confirm(self, event=None):
        try:
            values = {name: int(entry.get()) for name, entry in self.entries.items()}
        except ValueError:
            messagebox.showerror('Параметри', 'Усі поля мають містити цілі числа.', parent=self)
            return
        try:
            params = Parameters(**values)
        except ValueError as error:
            messagebox.showerror('Параметри', str(error), parent=self)
            return
        self.destroy()
        self.execute(params)


class Application:
    def __init__(self, root):
        self.root = root
        self.params = None
        self.dialog = None
        self.logs = queue.Queue()
        self.session = Session(self.logs.put)
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.future = None
        self.closing = False
        root.title('Lab6 — Менеджер TCP')
        root.protocol('WM_DELETE_WINDOW', self.close)
        root.minsize(464, 196)
        root.geometry('510x219+12+38')
        menu = tk.Menu(root, tearoff=False)
        self.run_menu = tk.Menu(menu, tearoff=False)
        self.run_menu.add_command(label='Новий сеанс…', command=self.input)
        self.run_menu.add_separator()
        self.run_menu.add_command(label='Вихід', command=self.close)
        menu.add_cascade(label='Сеанс', menu=self.run_menu)
        root.configure(menu=menu)

        frame = ttk.Frame(root, padding=12)
        frame.pack(fill='both', expand=True)
        ttk.Label(frame, text=f'Lab6  ·  PID {os.getpid()}  ·  TCP 127.0.0.1',
                  font=('TkDefaultFont', 13, 'bold')).pack(anchor='w')
        self.status = tk.StringVar(value='Варіант 0. Оберіть «Сеанс → Новий сеанс».')
        ttk.Label(frame, textvariable=self.status).pack(anchor='w', pady=(5, 7))
        self.history = tk.Listbox(frame, height=6, activestyle='none')
        self.history.pack(fill='both', expand=True)
        self.poll_id = root.after(30, self.poll)

    def input(self):
        if self.future is not None or self.closing:
            return
        if self.dialog is not None and self.dialog.winfo_exists():
            self.dialog.lift()
            return
        self.dialog = ParametersDialog(self.root, self.params, self.start)

    def layout(self):
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        left_w = min(420, int(screen_w * 0.35))
        right_w = min(820, screen_w - left_w - 50)
        height = max(160, min(screen_h - 362, 500))
        self.root.geometry('510x219+12+38')
        return (f'{left_w}x{height}+12+319',
                f'{right_w}x{height}+{left_w + 28}+319')

    def start(self, params):
        if self.future is not None or self.closing:
            return
        self.params = params
        self.history.delete(0, 'end')
        self.status.set('Виконується сеанс…')
        self.run_menu.entryconfigure(0, state='disabled')
        self.future = self.executor.submit(self.session.run, params, self.layout())

    def poll(self):
        while not self.logs.empty():
            self.history.insert('end', self.logs.get_nowait())
            self.history.see('end')
        if self.future is not None and self.future.done() and not self.closing:
            error = self.future.exception()
            self.future = None
            self.run_menu.entryconfigure(0, state='normal')
            if error is None:
                self.status.set('Готово. Можна запустити новий сеанс.')
                self.root.lift()
            else:
                self.status.set('Сеанс завершився з помилкою.')
                messagebox.showerror('Lab6', str(error), parent=self.root)
        if not self.closing:
            self.poll_id = self.root.after(30, self.poll)

    def close(self):
        if self.closing:
            return
        self.closing = True
        self.root.after_cancel(self.poll_id)
        self.status.set('Завершення Object2 та Object3…')
        self.run_menu.entryconfigure(0, state='disabled')
        self.future = self.executor.submit(self.session.close)
        self.finish_close()

    def finish_close(self):
        if not self.future.done():
            self.root.after(50, self.finish_close)
            return
        self.executor.shutdown(wait=False)
        self.root.destroy()


def main():
    root = tk.Tk()
    Application(root)
    root.mainloop()


if __name__ == '__main__':
    main()

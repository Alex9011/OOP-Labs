"""Object2 генерує таблицю цілих точок і копіює CSV до буфера обміну."""
from tkinter import ttk

from points import Parameters, checksum, encode_points
from worker import Worker, run_worker


class PointTable(Worker):
    def __init__(self, root):
        super().__init__(root, 'Object2', 'Таблиця точок')
        frame = ttk.Frame(self.body)
        frame.pack(fill='both', expand=True, pady=(8, 0))
        self.tree = ttk.Treeview(frame, columns=('№', 'x', 'y'), show='headings')
        for column in self.tree['columns']:
            self.tree.heading(column, text=column)
            self.tree.column(column, width=70, minwidth=45, anchor='center')
        scroll = ttk.Scrollbar(frame, orient='vertical', command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.grid(row=0, column=0, sticky='nsew')
        scroll.grid(row=0, column=1, sticky='ns')
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)

    def handle(self, command, data):
        if command != 'GENERATE':
            return super().handle(command, data)
        self.status.set('Генерування точок…')
        try:
            params = Parameters(**data['params'])
            points = params.generate()
            text = encode_points(points)
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            self.root.update_idletasks()
            self.tree.delete(*self.tree.get_children())
            for index, (x, y) in enumerate(points, 1):
                self.tree.insert('', 'end', values=(index, x, y))
        except Exception:
            self.status.set('Помилка під час генерування')
            raise
        self.status.set(f'Точок: {len(points)}. CSV записано до буфера обміну.')
        return {'state': 'READY', 'count': len(points), 'checksum': checksum(text)}


def main():
    run_worker('Object2', PointTable)


if __name__ == '__main__':
    main()

"""Object3 отримує масив через TCP та малює графік на Canvas."""
import tkinter as tk

from points import Parameters, validate_points
from worker import Worker, run_worker


def ticks(low, high):
    return sorted({low + (high - low) * i // 5 for i in range(6)})


class Graph(Worker):
    def __init__(self, root):
        super().__init__(root, 'Object3', 'Графік y = f(x)')
        self.points = []
        self.params = None
        self.canvas = tk.Canvas(self.body, background='white', highlightthickness=0)
        self.canvas.pack(fill='both', expand=True, pady=(8, 0))
        self.canvas.bind('<Configure>', self.draw)

    def handle(self, command, data):
        if command != 'PLOT':
            return super().handle(command, data)
        self.status.set('Обробка точок, отриманих через TCP…')
        try:
            params = Parameters(**data['params'])
            points = validate_points(data['points'], params)
            self.points = sorted(points, key=lambda point: point[0])
            self.params = params
            self.draw()
        except Exception:
            self.status.set('Помилка під час обробки або побудови')
            raise
        self.status.set(f'Отримано через TCP: {len(self.points)} точок. Порядок за зростанням x.')
        return {'state': 'DRAWN', 'count': len(self.points)}

    def draw(self, event=None):
        c = self.canvas
        c.delete('all')
        if self.params is None:
            c.create_text(c.winfo_width() / 2, c.winfo_height() / 2,
                          text='Графік з’явиться після запуску Lab6', fill='#52616e')
            return
        p = self.params
        xmin, xmax = (p.xMin, p.xMax) if p.xMin != p.xMax else (p.xMin - 1, p.xMax + 1)
        ymin, ymax = (p.yMin, p.yMax) if p.yMin != p.yMax else (p.yMin - 1, p.yMax + 1)
        left, top = 70, 27
        right, bottom = c.winfo_width() - 24, c.winfo_height() - 37
        if right <= left or bottom <= top:
            return

        def screen_x(x):
            return left + (x - xmin) * (right - left) / (xmax - xmin)

        def screen_y(y):
            return bottom - (y - ymin) * (bottom - top) / (ymax - ymin)

        for x in ticks(xmin, xmax):
            sx = screen_x(x)
            c.create_line(sx, top, sx, bottom + 4, fill='#dde5ed')
            c.create_text(sx, bottom + 14, text=str(x), font=('TkDefaultFont', 8))
        for y in ticks(ymin, ymax):
            sy = screen_y(y)
            c.create_line(left - 4, sy, right, sy, fill='#dde5ed')
            c.create_text(left - 8, sy, text=str(y), anchor='e', font=('TkDefaultFont', 8))
        if xmin < 0 < xmax:
            xzero = screen_x(0)
            c.create_line(xzero, top, xzero, bottom, fill='#9caebd')
        if ymin < 0 < ymax:
            yzero = screen_y(0)
            c.create_line(left, yzero, right, yzero, fill='#9caebd')
        c.create_line(left, top - 8, left, bottom, arrow='first', fill='#334352')
        c.create_line(left, bottom, right + 12, bottom, arrow='last', fill='#334352')
        c.create_text(right + 10, bottom - 12, text='x')
        c.create_text(left - 12, top - 12, text='y')
        coords = [(screen_x(x), screen_y(y)) for x, y in self.points]
        if len(coords) > 1:
            c.create_line(*(part for point in coords for part in point),
                          fill='#174b8a', width=2)
        for x, y in coords:
            c.create_oval(x-3, y-3, x+3, y+3, fill='#174b8a', outline='white')


def main():
    run_worker('Object3', Graph)


if __name__ == '__main__':
    main()

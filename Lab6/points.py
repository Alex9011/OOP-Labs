"""Параметри варіанта 0 та текстовий формат масиву точок."""
from dataclasses import dataclass
from hashlib import sha256
from random import randint


@dataclass(frozen=True)
class Parameters:
    nPoint: int
    xMin: int
    xMax: int
    yMin: int
    yMax: int

    def __post_init__(self):
        values = (self.nPoint, self.xMin, self.xMax, self.yMin, self.yMax)
        if any(type(value) is not int for value in values):
            raise ValueError('Усі параметри мають бути цілими числами.')
        if not 1 <= self.nPoint <= 1000:
            raise ValueError('nPoint має бути від 1 до 1000.')
        if self.xMin > self.xMax or self.yMin > self.yMax:
            raise ValueError('Мінімум має бути меншим або рівним максимуму.')
        if any(abs(value) > 999999 for value in values[1:]):
            raise ValueError('Координати мають бути в межах ±999999.')

    def generate(self):
        return [(randint(self.xMin, self.xMax), randint(self.yMin, self.yMax))
                for _ in range(self.nPoint)]


def encode_points(points):
    return 'x,y\n' + ''.join(f'{x},{y}\n' for x, y in points)


def checksum(text):
    return sha256(text.replace('\r\n', '\n').encode()).hexdigest()


def decode_points(text, params, expected):
    if checksum(text) != expected:
        raise ValueError('Буфер обміну змінився. Повторіть сеанс.')
    header, *rows = text.splitlines()
    if header != 'x,y' or len(rows) != params.nPoint:
        raise ValueError('Некоректний формат або кількість точок.')
    points = []
    for row in rows:
        x, y = map(int, row.split(','))
        if not (params.xMin <= x <= params.xMax and params.yMin <= y <= params.yMax):
            raise ValueError('Точка виходить за межі діапазонів.')
        points.append((x, y))
    return sorted(points, key=lambda point: point[0])

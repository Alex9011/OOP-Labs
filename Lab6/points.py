"""Параметри варіанта 0 та перевірка отриманого масиву точок."""
from dataclasses import dataclass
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


def validate_points(data, params):
    if not isinstance(data, list) or len(data) != params.nPoint:
        raise ValueError('Некоректна кількість точок.')
    points = []
    for point in data:
        if (not isinstance(point, (list, tuple)) or len(point) != 2
                or any(type(value) is not int for value in point)):
            raise ValueError('Кожна точка має містити два цілі числа.')
        x, y = point
        if not (params.xMin <= x <= params.xMax and params.yMin <= y <= params.yMax):
            raise ValueError('Точка виходить за межі діапазонів.')
        points.append((x, y))
    return points

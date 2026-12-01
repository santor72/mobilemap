from __future__ import annotations

from typing import TypedDict


class FiberColor(TypedDict):
    name: str
    hex: str
    stripes: int
    stripeColor: int


FIBER_PALETTE: dict[int, FiberColor] = {
    1: {"name": "белый", "hex": "#eeeeee", "stripes": 0, "stripeColor": 0},
    2: {"name": "красный", "hex": "#ff0000", "stripes": 0, "stripeColor": 0},
    3: {"name": "черный", "hex": "#000001", "stripes": 0, "stripeColor": 0},
    4: {"name": "желтый", "hex": "#ffff00", "stripes": 0, "stripeColor": 0},
    5: {"name": "синий", "hex": "#0000ff", "stripes": 0, "stripeColor": 0},
    6: {"name": "зеленый", "hex": "#00ff00", "stripes": 0, "stripeColor": 0},
    7: {"name": "оранжевый", "hex": "#ff8000", "stripes": 0, "stripeColor": 0},
    8: {"name": "серый", "hex": "#c0c0c0", "stripes": 0, "stripeColor": 0},
    9: {"name": "коричневый", "hex": "#804000", "stripes": 0, "stripeColor": 0},
    10: {"name": "бирюзовый", "hex": "#30d5c8", "stripes": 0, "stripeColor": 0},
    11: {"name": "фиолетовый", "hex": "#800080", "stripes": 0, "stripeColor": 0},
    12: {"name": "розовый", "hex": "#ff80ff", "stripes": 0, "stripeColor": 0},
    13: {"name": "красный-метка", "hex": "#ff0000", "stripes": 1, "stripeColor": 1},
    14: {"name": "белый-метка", "hex": "#eeeeee", "stripes": 1, "stripeColor": 2},
    15: {"name": "черный-метка", "hex": "#000000", "stripes": 2, "stripeColor": 1},
    16: {"name": "желтый-метка", "hex": "#ffff00", "stripes": 1, "stripeColor": 1},
    17: {"name": "синий-метка", "hex": "#0000ff", "stripes": 2, "stripeColor": 2},
    18: {"name": "зеленый-метка", "hex": "#00ff00", "stripes": 1, "stripeColor": 2},
    19: {"name": "оранжевый-метка", "hex": "#ff8000", "stripes": 1, "stripeColor": 1},
    20: {"name": "серый-метка", "hex": "#c0c0c0", "stripes": 1, "stripeColor": 1},
    21: {"name": "коричневый-метка", "hex": "#804000", "stripes": 2, "stripeColor": 2},
    22: {"name": "бирюзовый-метка", "hex": "#30d5c8", "stripes": 1, "stripeColor": 1},
    23: {"name": "фиолетовый-метка", "hex": "#800080", "stripes": 2, "stripeColor": 2},
    24: {"name": "розовый-метка", "hex": "#ff80ff", "stripes": 1, "stripeColor": 1},
    30: {"name": "натуральный", "hex": "#dedbde", "stripes": 0, "stripeColor": 0},
    32: {"name": "темно розовый", "hex": "#9e005c", "stripes": 0, "stripeColor": 0},
    33: {"name": "светло розовый", "hex": "#f49bc1", "stripes": 0, "stripeColor": 0},
    34: {"name": "голубой", "hex": "#6ccff7", "stripes": 0, "stripeColor": 0},
}

UNKNOWN_COLOR: FiberColor = {
    "name": "нет данных",
    "hex": "#000000",
    "stripes": 0,
    "stripeColor": 0,
}


def fiber_color(code: int) -> FiberColor:
    return FIBER_PALETTE.get(code, UNKNOWN_COLOR)

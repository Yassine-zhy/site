"""Les calculs des grandes pièces de l'étape 66 : ranger des bulles, remplir une carte de chaleur, classer une course.
Aucun affichage ni réseau ici : tout se teste (tests/test_showpieces.py)."""

from __future__ import annotations

import math
from datetime import datetime, timedelta

SMALLEST = 0.115  # rayon minimal d'une bulle, en part de la plus grande : en dessous, on ne peut plus la viser


def radii(values: list[float], smallest: float = SMALLEST) -> list[float]:
    """Rayons relatifs (la plus grande = 1) : la SURFACE suit la valeur ; les plus petites sont un peu agrandies."""
    top = max(values, default=0)
    return [max(math.sqrt(max(v, 0) / top), smallest) for v in values] if top > 0 else [1.0 for _ in values]


def pack(sizes: list[float], ratio: float = 2.2, gap: float = 0.025) -> tuple[list[tuple[float, float, float]], float, float]:
    """Range des cercles sans qu'ils se touchent, dans un cadre de proportions `ratio` (largeur / hauteur).

    Chaque cercle, du plus grand au plus petit, se pose contre deux cercles déjà placés, le plus près possible du centre
    (les distances en hauteur comptent `ratio` fois plus, ce qui étale le nuage en largeur).
    Renvoie [(x, y, rayon), …] dans l'ordre de `sizes`, puis la largeur et la hauteur du cadre, qui commence en (0, 0)."""
    order = sorted(range(len(sizes)), key=lambda i: -sizes[i])
    placed: list[tuple[float, float, float]] = []
    where: dict[int, tuple[float, float, float]] = {}
    for i in order:
        r = sizes[i]
        if not placed:
            spots = [(0.0, 0.0)]
        elif len(placed) == 1:
            x, y, big = placed[0]
            spots = [(x + big + r + gap, y)]
        else:
            spots = []
            for a in range(len(placed)):
                for b in range(a):
                    spots += _touching(placed[a], placed[b], r, gap)
        free = [(x, y) for x, y in spots
                if all((x - px) ** 2 + (y - py) ** 2 >= (r + pr + gap) ** 2 - 1e-7 for px, py, pr in placed)]
        x, y = min(free, key=lambda p: max(abs(p[0]) + r, (abs(p[1]) + r) * ratio) + math.hypot(*p) * 0.05)
        placed.append((x, y, r))
        where[i] = (x, y, r)
    if not placed:
        return [], 1.0, 1.0
    left, right = min(x - r for x, _, r in placed), max(x + r for x, _, r in placed)
    top, bottom = min(y - r for _, y, r in placed), max(y + r for _, y, r in placed)
    return [(where[i][0] - left, where[i][1] - top, where[i][2]) for i in range(len(sizes))], right - left, bottom - top


def _touching(a, b, r: float, gap: float) -> list[tuple[float, float]]:
    """Les deux places où un cercle de rayon r touche à la fois a et b (aucune s'ils sont trop loin l'un de l'autre)."""
    ra, rb = a[2] + r + gap, b[2] + r + gap
    dx, dy = b[0] - a[0], b[1] - a[1]
    d = math.hypot(dx, dy)
    if d == 0 or d > ra + rb:
        return []
    along = (ra * ra - rb * rb + d * d) / (2 * d)
    side = math.sqrt(max(ra * ra - along * along, 0))
    x, y = a[0] + along * dx / d, a[1] + along * dy / d
    return [(x - side * dy / d, y + side * dx / d), (x + side * dy / d, y - side * dx / d)]


def heat(volume: list[dict], keys: list[str], now: datetime) -> tuple[list[datetime], dict[str, list[int]], int]:
    """Les 24 dernières heures, une ligne par rubrique : (heures, {rubrique: dépêches par heure}, maximum)."""
    hour = now.replace(minute=0, second=0, microsecond=0)
    hours = [hour - timedelta(hours=h) for h in range(23, -1, -1)]
    counts = {(row["heure"], row["categorie"]): int(row["depeches"]) for row in volume}
    grid = {key: [counts.get((h, key), 0) for h in hours] for key in keys}
    return hours, grid, max((n for line in grid.values() for n in line), default=0)


def ranking(last: dict[str, float]) -> list[tuple[str, float]]:
    """Le classement d'une course en base 100 : [(symbole, variation en %), …], du premier au dernier."""
    return sorted(((symbol, value - 100) for symbol, value in last.items() if math.isfinite(value)),
                  key=lambda item: item[1], reverse=True)


def scale(values: list[float], target: float) -> tuple[float, float]:
    """L'échelle commune des chiffres géants : de 0 (ou moins si une valeur est négative) à un peu plus que le maximum."""
    return min(0.0, math.floor(min([*values, target]))), max(4.0, float(math.ceil(max([*values, target]) + 0.4)))

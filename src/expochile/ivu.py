"""Índices de valor unitario y descomposición del valor.

Las funciones reciben celdas pareadas y no dependen de archivos ni de la base.
Las ecuaciones citadas son del manual del FMI (METODOLOGIA_IVU.md, sección 5).
"""

import math
from collections.abc import Iterable, Sequence
from typing import NamedTuple


class Celda(NamedTuple):
    """Un producto en dos años: valor FOB y cantidad, en la misma unidad."""

    v0: float
    v1: float
    q0: float
    q1: float


class Indice(NamedTuple):
    laspeyres: float
    paasche: float
    fisher: float
    cantidad: float
    valor: float


class Efectos(NamedTuple):
    valor_unitario: float
    cantidad: float


def relativo(celda: Celda) -> float:
    """r = u(t) / u(t-1), con u = V / Q."""
    return (celda.v1 / celda.q1) / (celda.v0 / celda.q0)


def fisher(celdas: Iterable[Celda]) -> Indice:
    """Fisher con relativos ponderados por valor FOB (16.8, 16.9 y §16.21)."""
    celdas = list(celdas)
    _validar(celdas)
    total0 = math.fsum(c.v0 for c in celdas)
    total1 = math.fsum(c.v1 for c in celdas)
    laspeyres = math.fsum(c.v0 / total0 * relativo(c) for c in celdas)
    paasche = 1 / math.fsum(c.v1 / total1 / relativo(c) for c in celdas)
    indice = math.sqrt(laspeyres * paasche)
    valor = total1 / total0
    return Indice(laspeyres, paasche, indice, valor / indice, valor)


def media_logaritmica(a: float, b: float) -> float:
    """L(a, b) = (a - b) / (ln a - ln b), y L(a, a) = a."""
    if math.isclose(a, b, rel_tol=1e-9):
        return (a + b) / 2
    return (a - b) / math.log(a / b)


def descomponer(celdas: Iterable[Celda]) -> Efectos:
    """Reparte la variación del valor con LMDI. Ambos efectos la suman exacta."""
    celdas = list(celdas)
    _validar(celdas)
    pesos = [media_logaritmica(c.v1, c.v0) for c in celdas]
    return Efectos(
        math.fsum(w * math.log(relativo(c)) for w, c in zip(pesos, celdas, strict=True)),
        math.fsum(w * math.log(c.q1 / c.q0) for w, c in zip(pesos, celdas, strict=True)),
    )


def _validar(celdas: Sequence[Celda]) -> None:
    if not celdas:
        raise ValueError("no hay celdas pareadas")
    if any(min(c) <= 0 for c in celdas):
        raise ValueError("cada celda necesita valor y cantidad positivos en ambos años")

"""Índices de valor unitario y descomposición del valor.

Las funciones reciben celdas pareadas y no dependen de archivos ni de la base.
Las ecuaciones citadas son del manual del FMI (METODOLOGIA_IVU.md, sección 5).
"""

import math
from collections.abc import Iterable
from typing import NamedTuple


class Celda(NamedTuple):
    """Un producto en dos años: valor FOB y cantidad, en la misma unidad."""

    v0: float
    v1: float
    q0: float
    q1: float


class Sumas(NamedTuple):
    """Sumas de un conjunto de celdas. Bastan para todas las fórmulas."""

    v0: float
    v1: float
    v0_r: float  # Σ V(t-1) · r
    v1_r: float  # Σ V(t) / r
    v0_ln: float  # Σ V(t-1) · ln r
    v1_ln: float  # Σ V(t) · ln r
    valor_unitario: float  # efecto valor unitario, en dólares
    cantidad: float  # efecto cantidad, en dólares
    celdas: int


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


def media_logaritmica(a: float, b: float) -> float:
    """L(a, b) = (a - b) / (ln a - ln b), y L(a, a) = a."""
    if math.isclose(a, b, rel_tol=1e-9):
        return (a + b) / 2
    return (a - b) / math.log(a / b)


def terminos(celda: Celda, r: float | None = None) -> Sumas:
    """Aporte de una celda. Un relativo externo reemplaza al valor unitario."""
    if min(celda) <= 0:
        raise ValueError("cada celda necesita valor y cantidad positivos en ambos años")
    v0, v1, q0, q1 = celda
    if r is None:
        r = relativo(celda)
        cantidad = q1 / q0
    else:
        cantidad = v1 / v0 / r
    peso, ln_r = media_logaritmica(v1, v0), math.log(r)
    return Sumas(
        v0, v1, v0 * r, v1 / r, v0 * ln_r, v1 * ln_r, peso * ln_r, peso * math.log(cantidad), 1
    )


def acumular(partes: Iterable[Sumas]) -> Sumas:
    columnas = list(zip(*partes, strict=True))
    if not columnas:
        raise ValueError("no hay celdas pareadas")
    return Sumas(*map(math.fsum, columnas[:-1]), sum(columnas[-1]))


def indice(sumas: Sumas) -> Indice:
    """Fisher con relativos ponderados por valor FOB (16.8, 16.9 y §16.21)."""
    laspeyres = sumas.v0_r / sumas.v0
    paasche = sumas.v1 / sumas.v1_r
    ideal = math.sqrt(laspeyres * paasche)
    valor = sumas.v1 / sumas.v0
    return Indice(laspeyres, paasche, ideal, valor / ideal, valor)


def bennet(sumas: Sumas) -> Efectos:
    """Reparte la variación del valor con diferencias en vez de logaritmos (Bennet, 1920).

    El efecto valor unitario es la media de Σ q(t-1)·Δp y Σ q(t)·Δp.
    """
    valor_unitario = math.fsum((sumas.v0_r, -sumas.v0, sumas.v1, -sumas.v1_r)) / 2
    return Efectos(valor_unitario, sumas.v1 - sumas.v0 - valor_unitario)


def tornqvist(sumas: Sumas) -> float:
    """Media geométrica de los relativos, con la participación media de ambos años."""
    return math.exp((sumas.v0_ln / sumas.v0 + sumas.v1_ln / sumas.v1) / 2)


def montgomery_vartia(sumas: Sumas) -> float:
    """Índice de valor unitario coherente con LMDI: exp de la media de ln r.

    Pondera cada celda por L(V(t), V(t-1)) sobre la misma media del total.
    """
    return math.exp(sumas.valor_unitario / media_logaritmica(sumas.v1, sumas.v0))


def contribucion(parte: Sumas, total: Sumas) -> float:
    """Aporte aditivo de una parte a PF - 1 (17.41 a 17.43)."""
    ideal = indice(total).fisher
    base = (parte.v0_r - parte.v0) / total.v0
    actual = (parte.v1 - parte.v1_r) / total.v1
    return (base + ideal**2 * actual) / (1 + ideal)


def fisher(celdas: Iterable[Celda]) -> Indice:
    return indice(acumular(terminos(c) for c in celdas))


def descomponer(celdas: Iterable[Celda]) -> Efectos:
    """Reparte la variación del valor con LMDI. Ambos efectos la suman exacta."""
    sumas = acumular(terminos(c) for c in celdas)
    return Efectos(sumas.valor_unitario, sumas.cantidad)

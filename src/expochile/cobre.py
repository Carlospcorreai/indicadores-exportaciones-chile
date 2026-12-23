"""Valor unitario mensual del cobre frente al precio internacional.

Sirve para revisar los datos: no entra al cálculo de los índices. La diferencia de
cada mes se mide contra la relación habitual de su año (mediana de valor unitario
entre precio), porque el concentrado vale una fracción del precio del metal.

Los registros atípicos no entran al valor unitario. La diferencia con todos los
registros se informa aparte.
"""

import statistics
from collections import defaultdict
from typing import Any, NamedTuple

import duckdb

from expochile.base import leer_sql

REGISTRO = "un registro"
PROVISORIO = "precio provisorio"
ANTERIOR = "precio anterior al embarque"
POSTERIOR = "precio posterior al embarque"
VECINOS = "precio anterior o posterior al embarque"
SIN_CAUSA = "sin identificar"
MENOR = "diferencia menor"
COLUMNAS = {
    "anio": "INTEGER", "mes": "INTEGER", "producto": "VARCHAR", "fob_usd": "DOUBLE",
    "peso_neto_t": "DOUBLE", "peso_bruto_t": "DOUBLE", "valor_unitario": "DOUBLE",
    "precio_internacional": "DOUBLE", "diferencia": "DOUBLE", "ajuste": "DOUBLE",
    "parte_sin_ajuste": "DOUBLE", "cambio_precio_anterior": "DOUBLE",
    "cambio_precio_posterior": "DOUBLE", "registro_valor_unitario": "DOUBLE",
    "registro_peso_neto_t": "DOUBLE", "diferencia_sin_registro": "DOUBLE", "causa": "VARCHAR",
    "registros_atipicos": "INTEGER", "fob_atipico_usd": "DOUBLE",
    "peso_neto_atipico_t": "DOUBLE", "diferencia_con_todos": "DOUBLE",
}  # fmt: skip
Precios = dict[tuple[int, int], float]


class Mes(NamedTuple):
    """Lo que se sabe de un mes. Los cambios de precio son respecto del precio del mes."""

    diferencia: float
    # Diferencia al excluir el registro que más influye, y su valor unitario sobre el esperado.
    sin_registro: float | None
    registro: float | None
    parte_sin_ajuste: float
    cambio_anterior: float | None
    cambio_posterior: float | None


def explicar(mes: Mes, reglas: dict[str, Any]) -> str:
    """Primera causa que alcanza para explicar buena parte de la diferencia.

    Indica una causa compatible con los datos; no la demuestra.
    """
    if abs(mes.diferencia) < reglas["diferencia_min"]:
        return MENOR
    parte, veces = reglas["parte_explicada_min"], reglas["registro_veces"]
    if (
        mes.registro is not None
        and mes.sin_registro is not None
        and not 1 / veces <= mes.registro <= veces
        and abs(mes.sin_registro) <= (1 - parte) * abs(mes.diferencia)
    ):
        return REGISTRO

    def alcanza(cambio: float | None) -> bool:
        return (
            cambio is not None
            and cambio * mes.diferencia > 0
            and abs(cambio) >= parte * abs(mes.diferencia)
        )

    antes, despues = alcanza(mes.cambio_anterior), alcanza(mes.cambio_posterior)
    # Sin ajuste, el valor aún no recoge un precio posterior.
    if mes.parte_sin_ajuste >= reglas["parte_sin_ajuste_min"]:
        return PROVISORIO if antes else SIN_CAUSA
    if antes and despues:
        return VECINOS
    if despues:
        return POSTERIOR
    return ANTERIOR if antes else SIN_CAUSA


def _mover(anio: int, mes: int, meses: int) -> tuple[int, int]:
    total = anio * 12 + mes - 1 + meses
    return total // 12, total % 12 + 1


def _cambio(precios: Precios, anio: int, mes: int, meses: range) -> float | None:
    """Promedio del precio en otros meses, respecto del precio del mes."""
    otros = [precios[m] for k in meses if (m := _mover(anio, mes, k)) in precios]
    return statistics.fmean(otros) / precios[anio, mes] - 1 if otros else None


def comparar(
    con: duckdb.DuckDBPyConnection, precios: Precios, reglas: dict[str, Any]
) -> list[tuple[Any, ...]]:
    """Una fila por producto y mes, con su diferencia y la causa más probable."""
    filas = con.execute(leer_sql("cobre_mensual")).fetchall()
    relaciones: dict[tuple[str, int], list[float]] = defaultdict(list)
    for anio, mes, producto, fob, neto, *_ in filas:
        relaciones[producto, anio].append(1000 * fob / neto / precios[anio, mes])
    habitual = {clave: statistics.median(valores) for clave, valores in relaciones.items()}

    registros: list[tuple[Any, ...]] = []
    for fila in filas:
        anio, mes, producto, fob, neto, bruto, ajuste, sin_ajuste, r_fob, r_neto = fila[:10]
        atipicos, fob_atipico, neto_atipico = fila[10:]
        precio = precios[anio, mes]
        esperado = precio * habitual[producto, anio]
        unitario = 1000 * fob / neto
        registro = 1000 * r_fob / r_neto if r_neto else None
        detalle = Mes(
            diferencia=unitario / esperado - 1,
            sin_registro=1000 * (fob - r_fob) / (neto - r_neto) / esperado - 1 if r_neto else None,
            registro=registro / esperado if registro is not None else None,
            parte_sin_ajuste=sin_ajuste,
            cambio_anterior=_cambio(precios, anio, mes, range(-1, 0)),
            cambio_posterior=_cambio(precios, anio, mes, range(1, reglas["meses_posteriores"] + 1)),
        )
        registros.append((
            anio, mes, producto, fob, neto / 1000, bruto / 1000, unitario, precio,
            detalle.diferencia, ajuste, sin_ajuste, detalle.cambio_anterior,
            detalle.cambio_posterior, registro, r_neto / 1000 if r_neto else None,
            detalle.sin_registro, explicar(detalle, reglas), atipicos, fob_atipico,
            neto_atipico / 1000,
            1000 * (fob + fob_atipico) / (neto + neto_atipico) / esperado - 1,
        ))  # fmt: skip
    return registros

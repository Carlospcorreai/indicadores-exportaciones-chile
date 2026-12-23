"""Datos del tablero interactivo del informe.

El navegador calcula el IVU de cualquier selección de productos con las cuatro
sumas del Fisher de cada uno (informe/tablero.js).
"""

import json
import tomllib
from pathlib import Path
from typing import Any

from expochile.indices import PRINCIPAL, TODOS

SERVICIOS = "Exportación de servicios calificados por Aduanas"
MESES_CORTOS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
# Año de referencia de los índices del Banco Central, y primer año de sus series.
BASE_EXTERNA = 2018
INICIO_EXTERNA = 2013
SUMAS = ["fob_anterior", "fob_actual", "suma_laspeyres", "suma_paasche"]
# Meses de cobre con mayor diferencia que se destacan y explican.
MESES_DESTACADOS = 12
# Columnas del cobre mensual y sus decimales.
COBRE: dict[str, int | None] = {
    "valor_unitario": 1, "precio_internacional": 1, "diferencia": 5, "causa": None,
    "parte_sin_ajuste": 4, "cambio_precio_anterior": 4, "cambio_precio_posterior": 4,
    "registro_valor_unitario": 1, "registro_peso_neto_t": 1, "diferencia_sin_registro": 5,
    "registros_atipicos": 0, "diferencia_con_todos": 5,
}  # fmt: skip
# Sumas del Fisher en los datos del navegador: sin y con los registros atípicos.
JUEGOS = {PRINCIPAL: "sumas", TODOS: "todas"}
Datos = dict[str, list[dict[str, Any]]]


class ErrorTablero(RuntimeError):
    """El tablero pide un producto o una serie que no existe."""


def _mm(valor: float) -> float:
    return round(valor / 1e6, 4)


def cargar_comparables(ruta: Path) -> list[dict[str, Any]]:
    with ruta.open("rb") as archivo:
        return list(tomllib.load(archivo)["comparables"]["productos"])


def _productos(datos: Datos, anios: list[int]) -> list[dict[str, Any]]:
    productos: dict[str, dict[str, Any]] = {}
    n = len(anios)
    for f in datos["tablero_fob"]:
        p = productos.setdefault(f["producto"], {
            "nombre": f["producto"], "sector": f["sector"], "fob": [0.0] * n, "previo_final": 0.0,
            "sumas": [None] * (n - 1), "todas": [None] * (n - 1), "con_indice": False,
        })  # fmt: skip
        p["fob"][f["anio"] - anios[0]] = _mm(f["fob_usd"])
        if f["anio"] == anios[-1]:
            p["previo_final"] = _mm(f["fob_mismos_meses_anio_anterior_usd"])
    for f in datos["tablero_sumas"]:
        if f["producto"] not in productos:
            raise ErrorTablero(f"El tablero no tiene el valor de {f['producto']}")
        p = productos[f["producto"]]
        p["con_indice"] = True
        p[JUEGOS[f["variante"]]][f["anio"] - anios[0] - 1] = [_mm(f[c]) for c in SUMAS]
    return [productos[nombre] for nombre in sorted(productos)]


def _comparables(
    datos: Datos, anios: list[int], productos: list[dict[str, Any]], config: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    salida = []
    for c in config:
        if "sector" in c:
            nombres = [p["nombre"] for p in productos if p["sector"] == c["sector"]]
        elif c["productos"] == ["*"]:
            nombres = [p["nombre"] for p in productos if p["nombre"] != SERVICIOS]
        else:
            nombres = c["productos"]
        existentes = {p["nombre"] for p in productos}
        if not nombres or set(nombres) - existentes:
            raise ErrorTablero(f"{c['nombre']}: no están los productos {nombres}")
        series: dict[str, dict[str, list[float | None]]] = {}
        for f in datos["comparables"]:
            if f["comparable"] == c["nombre"] and f["anio"] in anios:
                medidas = series.setdefault(f["fuente"], {})
                valores = medidas.setdefault(f["medida"], [None] * len(anios))
                valores[f["anio"] - anios[0]] = round(f["valor"], 4)
        if not series:
            raise ErrorTablero(f"{c['nombre']}: no hay series externas")
        salida.append({"nombre": c["nombre"], "productos": nombres, "series": series})
    return salida


def _cobre(datos: Datos, reglas: dict[str, Any]) -> dict[str, Any]:
    """Valor unitario mensual y precio internacional, en columnas para que pese menos."""
    productos: dict[str, dict[str, list[Any]]] = {}
    meses: list[str] = []
    for f in datos["cobre_mensual"]:
        columnas = productos.setdefault(f["producto"], {c: [] for c in COBRE})
        for c, decimales in COBRE.items():
            valor = f[c]
            redondear = decimales is not None and valor is not None
            columnas[c].append(round(valor, decimales) if redondear else valor)
        mes = f"{MESES_CORTOS[f['mes'] - 1]} {f['anio']}"
        if mes not in meses:
            meses.append(mes)
    if any(len(c["causa"]) != len(meses) for c in productos.values()):
        raise ErrorTablero("Los productos de cobre no tienen los mismos meses")
    return {
        "meses": meses, "productos": productos, "reglas": reglas, "destacados": MESES_DESTACADOS,
    }  # fmt: skip


def armar(
    datos: Datos, parametros: dict[str, Any], config: list[dict[str, Any]], mes: str
) -> dict[str, Any]:
    periodo, lectura = parametros["periodo"], parametros["lectura"]
    anios = list(range(parametros["ivu"]["anio_base"], periodo["anio_final"] + 1))
    productos = _productos(datos, anios)
    return {
        "anios": anios,
        "inicio": anios[0],
        "respuesta": lectura["anio_respuesta"],
        "final": anios[-1],
        "meses": periodo["ultimo_mes_anio_final"],
        "mes": mes,
        "mes_corto": MESES_CORTOS[periodo["ultimo_mes_anio_final"] - 1],
        "bases": [anios[0], BASE_EXTERNA, lectura["anio_respuesta"]],
        "base_externa": BASE_EXTERNA,
        "inicio_externa": INICIO_EXTERNA,
        "limites": [lectura["laspeyres_paasche_min"], lectura["laspeyres_paasche_max"]],
        "cobertura_min": parametros["ivu"]["criterios"]["cobertura_minima"],
        "servicios": SERVICIOS,
        "productos": productos,
        "comparables": _comparables(datos, anios, productos, config),
        "cobre": _cobre(datos, parametros["precio_cobre"]),
    }


def pagina(tablero: dict[str, Any]) -> str:
    """HTML que Quarto agrega al final del informe: datos y programa (informe/tablero.js)."""
    texto = json.dumps(tablero, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    texto = texto.replace("<", "\\u003c")
    return (
        f'<script type="application/json" id="tablero-datos">{texto}</script>\n'
        '<script src="tablero.js"></script>\n'
    )

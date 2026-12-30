"""Distancia entre los concentrados de este proyecto y el índice del Banco Central.

Es una revisión posterior a los resultados y no entra al cálculo de los índices. El
informe cita sus tablas, así que se ejecuta antes. Agrega tres diferencias de medición,
una sobre otra, al Fisher del proyecto:

1. peso bruto en todos los años, porque parte del peso neto se declaraba seco hasta 2014;
2. precio definitivo estimado en los embarques que conservan el valor declarado al salir;
3. toneladas de cobre fino, según Cochilco, en vez de toneladas de mineral.

Lo que queda hasta el índice del Banco Central no tiene causa establecida.
"""

import csv
import math
from collections import defaultdict
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any, NamedTuple

import duckdb

from expochile import ivu

PRODUCTO = "Concentrados de cobre"
INICIO = 2013  # primer año del índice del Banco Central
SEPARACION = 2016  # desde este año la cantidad que publica se aleja del cobre fino
# El cambio de precio va del mes anterior al embarque al tercer mes posterior.
MES_DECLARADO, MES_DEFINITIVO = -1, 3
TOTAL = 1.0  # el valor recoge todo el cambio de precio
# Desde 2018, cerca de la mitad del valor de cada año conserva el precio declarado.
TRASPASO_DESDE = 2018
TRASPASO_AJUSTE_MAX = 0.7  # en logaritmos: un ajuste mayor que el doble no es de precio
TRASPASO_PESO_MIN = 100_000  # kilos
SECO_MAX = 0.96  # neto sobre bruto de un registro en peso seco

COLUMNAS = {
    "anio": "INTEGER", "fob_usd": "DOUBLE", "peso_neto_t": "DOUBLE", "peso_bruto_t": "DOUBLE",
    "parte_seca": "DOUBLE", "neto_bruto_seco": "DOUBLE", "cobre_fino_t": "DOUBLE",
    "ley": "DOUBLE", "parte_sin_ajuste": "DOUBLE", "alza_definitivo_min": "DOUBLE",
    "alza_definitivo_max": "DOUBLE", "alza_oficial": "DOUBLE", "ivu_proyecto": "DOUBLE",
    "ivu_bruto": "DOUBLE", "ivu_bruto_sin_pais": "DOUBLE", "ivu_bruto_puerto": "DOUBLE",
    "ivu_definitivo_min": "DOUBLE", "ivu_definitivo_max": "DOUBLE", "ivu_fino_min": "DOUBLE",
    "ivu_fino_max": "DOUBLE", "ivu_banco_central": "DOUBLE", "valor_banco_central": "DOUBLE",
    "cantidad_banco_central": "DOUBLE",
}  # fmt: skip
COLUMNAS_REPARTO = {
    "hasta": "INTEGER", "traspaso": "DOUBLE", "distancia": "DOUBLE", "peso": "DOUBLE",
    "precio_definitivo": "DOUBLE", "ley": "DOUBLE", "sin_causa": "DOUBLE",
}  # fmt: skip

COLUMNAS_COCHILCO = {
    "anio": "INTEGER", "cobre_fino_kt": "DOUBLE", "publicacion": "VARCHAR", "cuadro": "VARCHAR",
    "enlace": "VARCHAR", "sha256": "VARCHAR",
}  # fmt: skip
COLUMNAS_BANCO_CENTRAL = {
    "anio": "INTEGER", "cantidad_t": "INTEGER", "publicacion": "VARCHAR", "cuadro": "VARCHAR",
    "enlace": "VARCHAR", "sha256": "VARCHAR",
}  # fmt: skip
# Las dos primeras se transcriben de los PDF; make concentrados calcula las otras.
TABLAS = {
    "banco_central": COLUMNAS_BANCO_CENTRAL, "cochilco": COLUMNAS_COCHILCO,
    "concentrados": COLUMNAS, "reparto": COLUMNAS_REPARTO,
}  # fmt: skip
LECTURA = {"INTEGER": int, "DOUBLE": float, "VARCHAR": str}

REGISTROS = """
SELECT anio, mes, coalesce(pais, '') AS pais,
    coalesce(region, '') || '/' || coalesce(puerto_embarque, '') AS puerto,
    fob, fob_original, cantidad_base AS neto, peso_bruto AS bruto
FROM exportaciones
WHERE grupo = ? AND NOT es_servicio AND anio BETWEEN ? AND ?
    AND atipico IS NULL AND fob > 0 AND cantidad_base > 0 AND peso_bruto > 0
"""
TOTALES = """
SELECT e.anio, e.fob, e.neto, e.bruto, o.valor AS oficial
FROM (
    SELECT anio, fsum(fob) AS fob, fsum(cantidad_base) AS neto, fsum(peso_bruto) AS bruto
    FROM exportaciones
    WHERE grupo = $producto AND NOT es_servicio AND anio BETWEEN $inicio AND $fin GROUP BY anio
) AS e
LEFT JOIN (
    SELECT anio, fsum(valor) AS valor FROM oficial_codigo
    WHERE medida = 'monto' AND frecuencia = 'anual' AND concepto LIKE '%26030000%' GROUP BY anio
) AS o USING (anio)
"""
Precios = dict[tuple[int, int], float]


class ErrorConcentrados(RuntimeError):
    """Falta un año en una de las series que se comparan."""


class Registro(NamedTuple):
    anio: int
    mes: int
    pais: str
    puerto: str
    fob: float
    fob_original: float | None
    neto: float
    bruto: float

    @property
    def sin_ajuste(self) -> bool:
        """El valor es el declarado al exportar: el precio definitivo no se informó."""
        return bool(self.fob_original) and math.isclose(self.fob, self.fob_original, rel_tol=1e-9)


def cambio_precio(precios: Precios, anio: int, mes: int) -> float | None:
    """Precio del tercer mes posterior sobre el del mes anterior al embarque."""

    def precio(meses: int) -> float | None:
        total = anio * 12 + mes - 1 + meses
        return precios.get((total // 12, total % 12 + 1))

    antes, despues = precio(MES_DECLARADO), precio(MES_DEFINITIVO)
    return despues / antes if antes and despues else None


def definitivo(registro: Registro, precios: Precios, traspaso: float) -> float:
    """Valor con el precio definitivo estimado. Si ya trae ajuste, no cambia."""
    cambio = cambio_precio(precios, registro.anio, registro.mes)
    if not registro.sin_ajuste or cambio is None:
        return registro.fob
    return registro.fob * cambio**traspaso


def estimar_traspaso(registros: Iterable[Registro], precios: Precios) -> float:
    """Parte del cambio de precio que recogen los embarques ya ajustados.

    Pendiente de una regresión del ajuste sobre el cambio de precio, ambos en
    logaritmos, ponderada por el valor declarado.
    """
    puntos = []
    for r in registros:
        cambio = cambio_precio(precios, r.anio, r.mes)
        if r.anio < TRASPASO_DESDE or r.bruto <= TRASPASO_PESO_MIN or r.sin_ajuste:
            continue
        if not cambio or not r.fob_original or r.fob_original < 0:
            continue
        ajuste = math.log(r.fob / r.fob_original)
        if abs(ajuste) < TRASPASO_AJUSTE_MAX:
            puntos.append((r.fob_original, math.log(cambio), ajuste))
    if not puntos:
        raise ErrorConcentrados("No hay embarques ajustados para estimar el traspaso")
    peso = math.fsum(w for w, _, _ in puntos)
    x = math.fsum(w * a for w, a, _ in puntos) / peso
    y = math.fsum(w * b for w, _, b in puntos) / peso
    return math.fsum(w * (a - x) * (b - y) for w, a, b in puntos) / math.fsum(
        w * (a - x) ** 2 for w, a, _ in puntos
    )


def encadenar(
    registros: Iterable[Registro],
    fin: int,
    valor: Callable[[Registro], float],
    peso: Callable[[Registro], float],
    celda: Callable[[Registro], str],
) -> dict[int, float]:
    """Fisher anual encadenado de celdas mensuales, con INICIO = 1."""
    grupos: dict[tuple[int, int, str], list[tuple[float, float]]] = defaultdict(list)
    for r in registros:
        grupos[r.anio, r.mes, celda(r)].append((valor(r), peso(r)))
    sumas = {c: tuple(map(math.fsum, zip(*partes, strict=True))) for c, partes in grupos.items()}
    indice = {INICIO: 1.0}
    for anio in range(INICIO + 1, fin + 1):
        pares = [
            ivu.Celda(sumas[anio - 1, mes, clave][0], v1, sumas[anio - 1, mes, clave][1], q1)
            for (a, mes, clave), (v1, q1) in sumas.items()
            if a == anio and (anio - 1, mes, clave) in sumas
        ]
        indice[anio] = indice[anio - 1] * ivu.fisher(pares).fisher
    return indice


def leer_series(
    datos: Path, cochilco: Path, fin: int
) -> tuple[Precios, dict[str, dict[int, float]], dict[int, float]]:
    """Precio mensual, índices del Banco Central y cobre fino en toneladas."""

    def filas(ruta: Path) -> list[dict[str, str]]:
        if not ruta.exists():
            raise ErrorConcentrados(f"Falta {ruta.name}")
        with ruta.open(encoding="utf-8", newline="") as archivo:
            return list(csv.DictReader(archivo))

    precios = {
        (int(f["anio"]), int(f["mes"])): float(f["precio_internacional"])
        for f in filas(datos / "cobre_mensual.csv")
        if f["producto"] == "Cobre refinado"
    }
    central: dict[str, dict[int, float]] = {"precio": {}, "valor": {}}
    for f in filas(datos / "comparables.csv"):
        if (f["comparable"], f["fuente"]) == (PRODUCTO, "Banco Central"):
            central[f["medida"]][int(f["anio"])] = float(f["valor"])
    fino = {int(f["anio"]): 1000 * float(f["cobre_fino_kt"]) for f in filas(cochilco)}
    for nombre, serie in {**central, "cobre fino": fino}.items():
        faltan = set(range(INICIO, fin + 1)) - set(serie)
        if faltan:
            raise ErrorConcentrados(f"Falta {nombre} de {', '.join(map(str, sorted(faltan)))}")
    return precios, central, fino


def calcular(
    con: duckdb.DuckDBPyConnection,
    fin: int,
    precios: Precios,
    central: dict[str, dict[int, float]],
    fino: dict[int, float],
) -> tuple[list[tuple[Any, ...]], list[tuple[Any, ...]]]:
    """Filas por año y reparto de la distancia, en logaritmos."""
    registros = [
        Registro(*f) for f in con.execute(REGISTROS, [PRODUCTO, INICIO, fin]).fetchall()
    ]
    parametros = {"producto": PRODUCTO, "inicio": INICIO, "fin": fin}
    totales = {f[0]: f[1:] for f in con.execute(TOTALES, parametros).fetchall()}
    anios = range(INICIO, fin + 1)
    if set(totales) != set(anios):
        raise ErrorConcentrados("Faltan años en la base limpia: ejecuta make serie")
    traspasos = {"min": estimar_traspaso(registros, precios), "max": TOTAL}

    def fob(r: Registro) -> float:
        return r.fob

    def bruto(r: Registro) -> float:
        return r.bruto

    def pais(r: Registro) -> str:
        return r.pais

    proyecto = encadenar(registros, fin, fob, lambda r: r.neto, pais)
    con_bruto = encadenar(registros, fin, fob, bruto, pais)
    sin_pais = encadenar(registros, fin, fob, bruto, lambda r: "")
    puerto = encadenar(registros, fin, fob, bruto, lambda r: r.puerto)
    corregido = {
        n: encadenar(registros, fin, lambda r, t=t: definitivo(r, precios, t), bruto, pais)
        for n, t in traspasos.items()
    }
    ley = {a: fino[a] / (totales[a][2] / 1000) for a in anios}
    por_fino = {n: {a: s[a] * ley[INICIO] / ley[a] for a in anios} for n, s in corregido.items()}

    def cien(serie: dict[int, float], anio: int) -> float:
        return round(100 * serie[anio] / serie[INICIO], 6)

    filas = []
    for anio in anios:
        del_anio = [r for r in registros if r.anio == anio]
        valor = math.fsum(r.fob for r in del_anio)
        secos = [r for r in del_anio if r.neto < SECO_MAX * r.bruto]
        peso_seco = math.fsum(r.bruto for r in secos)
        fob_total, neto_total, bruto_total, oficial = totales[anio]
        alzas = [
            math.fsum(definitivo(r, precios, t) for r in del_anio) / valor - 1
            for t in traspasos.values()
        ]
        medidas = [
            peso_seco / math.fsum(r.bruto for r in del_anio),
            math.fsum(r.neto for r in secos) / peso_seco if secos else None,
            fino[anio],
            ley[anio],
            math.fsum(r.fob for r in del_anio if r.sin_ajuste) / valor,
            *alzas,
            oficial / fob_total - 1 if oficial else None,
        ]
        indices = [
            proyecto, con_bruto, sin_pais, puerto, corregido["min"], corregido["max"],
            por_fino["min"], por_fino["max"], central["precio"], central["valor"],
            {a: central["valor"][a] / central["precio"][a] for a in anios},
        ]  # fmt: skip
        filas.append((
            anio, round(fob_total, 2), round(neto_total / 1000, 3), round(bruto_total / 1000, 3),
            *(None if m is None else round(m, 6) for m in medidas),
            *(cien(serie, anio) for serie in indices),
        ))  # fmt: skip

    reparto = []
    for hasta in (fin - 1, fin):
        distancia = math.log(central["precio"][hasta] / central["precio"][INICIO] / proyecto[hasta])
        for nombre, traspaso in traspasos.items():
            partes = [
                math.log(con_bruto[hasta] / proyecto[hasta]),
                math.log(corregido[nombre][hasta] / con_bruto[hasta]),
                math.log(ley[INICIO] / ley[hasta]),
            ]
            partes.append(distancia - math.fsum(partes))
            reparto.append((hasta, *(round(x, 6) for x in (traspaso, distancia, *partes))))
    return filas, reparto


def guardar(ruta: Path, columnas: dict[str, str], filas: list[tuple[Any, ...]]) -> None:
    with ruta.open("w", encoding="utf-8", newline="") as archivo:
        escritor = csv.writer(archivo, lineterminator="\n")
        escritor.writerow(columnas)
        escritor.writerows(filas)


def leer_tablas(carpeta: Path) -> dict[str, list[dict[str, Any]]]:
    """Las tablas transcritas y las calculadas, para el informe. Los vacíos son nulos."""
    tablas = {}
    for nombre, columnas in TABLAS.items():
        ruta = carpeta / f"{nombre}.csv"
        if not ruta.exists():
            raise ErrorConcentrados(f"Falta {ruta.name}: ejecuta make concentrados")
        tipos = {c: LECTURA[tipo] for c, tipo in columnas.items()}
        with ruta.open(encoding="utf-8", newline="") as archivo:
            tablas[f"contraste_{nombre}"] = [
                {c: tipos[c](valor) if valor else None for c, valor in f.items()}
                for f in csv.DictReader(archivo)
            ]
    return tablas

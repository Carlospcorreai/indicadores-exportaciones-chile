"""Índices y descomposición de toda la serie, con sus variantes y contrastes.

Cada eslabón se resume en sumas (ivu.Sumas) por mes y grupo. De ellas salen el
índice anual, el mensual, el de año móvil y la descomposición en dólares.
"""

import math
import statistics
from collections import defaultdict
from collections.abc import Callable, Iterable
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any, NamedTuple

import duckdb

from expochile import atipicos, base, celdas, familias, resultados
from expochile.ivu import (
    Celda,
    Sumas,
    acumular,
    bennet,
    contribucion,
    indice,
    montgomery_vartia,
    terminos,
    tornqvist,
)


class Clave(NamedTuple):
    periodo: int
    grupo: str
    litio: bool
    grupo_b: bool
    atipico: bool


Atomos = dict[Clave, Sumas]
Partes = dict[tuple[str, bool, str], tuple[float, float]]
SUBINDICES: dict[str, Callable[[str, bool], bool]] = {
    "Cobre refinado": lambda g, _: g == "Cobre refinado",
    "Concentrados de cobre": lambda g, _: g == "Concentrados de cobre",
    "Otro cobre": lambda g, _: g == "Otro cobre",
    "Total cobre": lambda g, _: g != "No cobre",
    "Litio": lambda _, litio: litio,
    "No cobre sin litio": lambda g, litio: g == "No cobre" and not litio,
    "No cobre": lambda g, _: g == "No cobre",
    "Total": lambda *_: True,
}
PRINCIPAL = "principal"
TODOS = "con todos los registros"
SIN_PAIS = "sin separar por país"
MENSUAL = "celdas mensuales"
BENNET = "fórmula de Bennet"
DIRECTA = "comparación directa"
PRECIO_COBRE = "precio internacional en cátodos y concentrados"
ORIGINAL = "FOB original"
CATODOS_POR_PAIS = "cátodos por país"
# Versiones con celdas mensuales de los eslabones trimestrales. Solo las usan los índices
# por mes y los contrastes.
TODOS_MENSUAL = "con todos los registros, celdas mensuales"
SIN_PAIS_MENSUAL = "sin separar por país, celdas mensuales"
PARTES = [
    "nuevo o discontinuado",
    "sin celda comparable",
    "registro atípico",
    "no descomponible",
]
CELDAS = """
SELECT codigo, categoria, periodo, grupo, categoria = 'Litio', homogeneidad = 'B', atipico,
    v0, v1, q0, q1
FROM celdas_clasificadas WHERE estado = 'pareada' ORDER BY codigo, pais, periodo
"""
# La tabla oficial pudo conservar los registros atípicos o corregirlos: vale la comparación
# que deja la razón más cerca de 1.
FACTORES = """
CREATE OR REPLACE MACRO factor_revision(oficial, archivo, atipico) AS
    CASE
        WHEN NOT coalesce(oficial > 0 AND archivo > 0, false) THEN 1
        WHEN NOT oficial > atipico THEN oficial / archivo
        ELSE CASE
            WHEN abs(ln((oficial - atipico) / archivo)) <= abs(ln(oficial / archivo))
                THEN (oficial - atipico) / archivo
            ELSE oficial / archivo
        END
    END;
CREATE OR REPLACE TABLE factores AS
WITH filas AS (
    SELECT anio, CASE WHEN anio IN (SELECT anio FROM anios_mensuales) THEN mes END AS mes,
        codigo, fob, peso_bruto, atipico IS NOT NULL AS es_atipico
    FROM exportaciones
),
a AS (
    SELECT anio, mes, codigo,
        sum(fob) FILTER (NOT es_atipico) AS fob,
        coalesce(sum(fob) FILTER (es_atipico), 0) AS fob_atipico,
        sum(peso_bruto) FILTER (NOT es_atipico) AS peso,
        coalesce(sum(peso_bruto) FILTER (es_atipico), 0) AS peso_atipico
    FROM filas GROUP BY ALL
),
o AS (
    SELECT anio, mes, concepto AS codigo,
        sum(valor) FILTER (medida = 'monto') AS fob, sum(valor) FILTER (medida = 'peso') AS peso
    FROM oficial_codigo
    WHERE (frecuencia = 'mensual') = (anio IN (SELECT anio FROM anios_mensuales))
    GROUP BY ALL
)
SELECT a.anio, a.mes, a.codigo,
    factor_revision(o.fob, a.fob, a.fob_atipico) AS factor_fob,
    factor_revision(o.peso, a.peso, a.peso_atipico) AS factor_peso
FROM a JOIN o ON o.anio = a.anio AND o.codigo = a.codigo AND o.mes IS NOT DISTINCT FROM a.mes
"""


class Trabajo(NamedTuple):
    parametros: dict[str, Any]
    capitulos_c: list[str]
    salidas: Path
    referencias: Path
    limites: Path
    anterior: int
    actual: int
    precios: dict[tuple[int, int], float]


class Eslabon(NamedTuple):
    """Resultado de un par de años."""

    actual: int
    escenarios: dict[str, Atomos]
    # Valor de ambos años por estado, en el cálculo principal y con todos los registros.
    partes: dict[str, Partes]
    productos: list[tuple[str, str, str, Sumas]]
    tablero: list[tuple[str, str, Sumas]] = []


def _sumar(
    con: duckdb.DuckDBPyConnection,
    relativo_externo: Callable[[str, str, int], float | None] = lambda *_: None,
) -> Atomos:
    listas: dict[Clave, list[Sumas]] = defaultdict(list)
    for codigo, _, periodo, grupo, litio, b, atipico, *valores in con.execute(CELDAS).fetchall():
        aporte = terminos(Celda(*valores), relativo_externo(codigo, grupo, periodo))
        listas[Clave(periodo, grupo, litio, b, atipico)].append(aporte)
    return {clave: acumular(lista) for clave, lista in sorted(listas.items())}


def _productos(con: duckdb.DuckDBPyConnection) -> list[tuple[str, str, str, Sumas]]:
    listas: dict[tuple[str, str, str], list[Sumas]] = defaultdict(list)
    for codigo, categoria, _, grupo, _, _, _, *valores in con.execute(CELDAS).fetchall():
        listas[codigo, categoria, grupo].append(terminos(Celda(*valores)))
    return [(*clave, acumular(lista)) for clave, lista in sorted(listas.items())]


def _tablero(con: duckdb.DuckDBPyConnection, variante: str) -> list[tuple[str, str, Sumas]]:
    """Sumas por producto del tablero.

    Las sumas se agregan entre productos: con ellas el tablero calcula el Fisher
    de cualquier selección.
    """
    listas: dict[str, list[Sumas]] = defaultdict(list)
    for _, categoria, _, grupo, _, _, _, *valores in con.execute(CELDAS).fetchall():
        producto = categoria if grupo == "No cobre" else grupo
        listas[producto].append(terminos(Celda(*valores)))
    return [(variante, producto, acumular(lista)) for producto, lista in sorted(listas.items())]


def _partes(con: duckdb.DuckDBPyConnection) -> Partes:
    """Valor de ambos años por grupo y estado; los servicios van aparte."""
    filas = con.execute(
        """
        SELECT grupo, coalesce(categoria = 'Litio', false),
            CASE WHEN motivo = 'servicio' THEN 'servicio' ELSE estado END,
            coalesce(sum(v0), 0), coalesce(sum(v1), 0)
        FROM celdas_clasificadas GROUP BY ALL ORDER BY ALL
        """
    ).fetchall()
    return {(grupo, litio, estado): (v0, v1) for grupo, litio, estado, v0, v1 in filas}


def calcular(trabajo: Trabajo) -> Eslabon:
    """Todas las variantes de un eslabón. Se ejecuta en un proceso propio."""
    parametros, anterior, actual = trabajo.parametros, trabajo.anterior, trabajo.actual
    criterios, regla = parametros["ivu"]["criterios"], parametros["registros_atipicos"]
    consecutivos = actual - anterior == 1
    rutas = [trabajo.salidas / f"{anio}.parquet" for anio in (anterior, actual)]
    with base.conectar(
        parametros, rutas, trabajo.referencias, base.UN_HILO, trabajo.limites
    ) as con:
        # Cada variante relee las filas: tenerlas en una tabla evita rehacer la vista.
        con.execute("CREATE TABLE filas_exportacion AS SELECT * FROM exportaciones")
        con.execute("DROP VIEW exportaciones")
        con.execute("ALTER TABLE filas_exportacion RENAME TO exportaciones")
        if not consecutivos:
            familias.crear_directa(con, anterior, actual)

        def construir(
            filas: str = resultados.ARCHIVO, *, corregir_medida: bool = True, **opciones: Any
        ) -> None:
            medida = regla["cambio_medida"] if corregir_medida else atipicos.SIN_LIMITE
            base.fijar(con, "cambio_medida", medida)
            celdas.construir(con, actual, filas, anio_anterior=anterior, **opciones)
            celdas.ajustar_c(con, parametros)

        def preparar(codigos_sin_pais: str | None = None) -> None:
            celdas.preparar(con, parametros, trabajo.capitulos_c)
            if codigos_sin_pais is not None:
                con.execute("DELETE FROM codigos_sin_pais")
                con.execute(f"INSERT INTO codigos_sin_pais {codigos_sin_pais}")

        preparar()
        construir()
        escenarios = {PRINCIPAL: _sumar(con)}
        partes = {PRINCIPAL: _partes(con)}
        productos, tablero = _productos(con), _tablero(con, PRINCIPAL)
        catodos = parametros["ivu"]["codigos_catodos"]

        def con_precio(*grupos: str) -> Atomos:
            """Usa el precio internacional en los cátodos y en los grupos pedidos."""

            def relativo(codigo: str, grupo: str, mes: int) -> float | None:
                if codigo not in catodos and grupo not in grupos:
                    return None
                return trabajo.precios[actual, mes] / trabajo.precios[anterior, mes]

            return _sumar(con, relativo)

        if consecutivos:
            escenarios["precio internacional en los cátodos"] = con_precio()
            escenarios[PRECIO_COBRE] = con_precio("Concentrados de cobre")

        # El cálculo anterior a la regla de registros atípicos (METODOLOGIA_IVU.md, 7.4).
        trimestral = actual in criterios["eslabones_trimestrales_todos"]
        frecuencia = "trimestre" if trimestral else criterios["frecuencia_celda"]
        construir(atipicos.TODOS, corregir_medida=False, frecuencia=frecuencia)
        escenarios[TODOS], partes[TODOS] = _sumar(con), _partes(con)
        tablero += _tablero(con, TODOS)
        if not consecutivos:
            return Eslabon(actual, escenarios, partes, productos)
        if trimestral:
            construir(atipicos.TODOS, corregir_medida=False, frecuencia="mes")
            escenarios[TODOS_MENSUAL] = _sumar(con)

        con.execute("CREATE OR REPLACE TABLE anios_mensuales (anio INTEGER)")
        con.executemany(
            "INSERT INTO anios_mensuales VALUES (?)",
            [(a,) for a in parametros["revisiones"]["anios_mensuales"]],
        )
        con.execute(FACTORES)
        kilos = "SELECT * REPLACE (peso_bruto AS cantidad, '6' AS unidad) FROM exportaciones"
        minimo, maximo = regla["factor_min"], regla["factor_max"]
        variantes: list[tuple[str, str, dict[str, Any]]] = [
            ("límites de 1,5 rangos", atipicos.con_limites(1.5, minimo, maximo), {}),
            ("solo 100 veces la mediana", atipicos.con_limites(0.0, 100.0, 100.0), {}),
            ("cantidad estimada", atipicos.ESTIMADA, {}),
            ("sin corregir la medida", resultados.ARCHIVO, {"corregir_medida": False}),
            ("cifras oficiales revisadas", resultados.REVISADO, {}),
            ("año completo", resultados.ARCHIVO, {"frecuencia": "anio"}),
            ("peso bruto", kilos, {}),
            (ORIGINAL, resultados.SIN_AJUSTES, {}),
        ]
        trimestral = actual in criterios["eslabones_trimestrales"]
        if trimestral:
            variantes.append((MENSUAL, resultados.ARCHIVO, {"frecuencia": "mes"}))
        for nombre, filas, opciones in variantes:
            construir(filas, **opciones)
            escenarios[nombre] = _sumar(con)
        preparar(
            "SELECT DISTINCT codigo FROM exportaciones WHERE codigo IS NOT NULL "
            "UNION SELECT familia FROM familias"
        )
        construir()
        escenarios[SIN_PAIS] = _sumar(con)
        if trimestral:
            construir(frecuencia="mes")
            escenarios[SIN_PAIS_MENSUAL] = _sumar(con)
        preparar("SELECT NULL WHERE false")
        construir()
        escenarios[CATODOS_POR_PAIS] = _sumar(con)
        cortos = ", ".join(f"('{codigo[:6]}')" for codigo in catodos)
        preparar(f"VALUES {cortos}")
        construir(seis_digitos=True)
        escenarios["6 dígitos"] = _sumar(con)
    if faltan := {*VARIANTES, *COMPLEMENTOS} - {*escenarios, *FILTROS, *IGUAL_AL_PRINCIPAL}:
        raise AssertionError(f"{actual}: faltan las variantes {sorted(faltan)}")
    return Eslabon(actual, escenarios, partes, productos, tablero)


def calcular_todos(trabajos: list[Trabajo]) -> list[Eslabon]:
    with ProcessPoolExecutor(max_workers=base.PROCESOS) as grupo:
        return list(grupo.map(calcular, trabajos))


# --- Tablas de resultados -------------------------------------------------------

SIN_CELDAS = "sin celdas atípicas"
FILTROS: dict[str, Callable[[Clave], bool]] = {
    SIN_CELDAS: lambda c: not c.atipico,
    "sin grupo B": lambda c: not c.grupo_b,
}
# Sin escenario propio, valen las sumas del cálculo principal: Bennet las reparte con otra
# fórmula, y las celdas mensuales solo cambian los eslabones trimestrales.
IGUAL_AL_PRINCIPAL = {BENNET, MENSUAL}
# METODOLOGIA_IVU.md, sección 12. La comparación directa se agrega en robustez.
VARIANTES = [
    PRINCIPAL,
    TODOS,
    "límites de 1,5 rangos",
    "solo 100 veces la mediana",
    "cantidad estimada",
    "sin corregir la medida",
    *FILTROS,
    SIN_PAIS,
    "año completo",
    MENSUAL,
    "6 dígitos",
    "cifras oficiales revisadas",
    "peso bruto",
    "precio internacional en los cátodos",
    PRECIO_COBRE,
    BENNET,
]
# Se informan, pero no cuentan para decidir si una conclusión es robusta.
COMPLEMENTOS = [CATODOS_POR_PAIS, ORIGINAL]
Filas = list[tuple[Any, ...]]


def reunir(atomos: Atomos, subindice: str, filtro: Callable[[Clave], bool]) -> Sumas | None:
    dentro = SUBINDICES[subindice]
    partes = [s for c, s in atomos.items() if dentro(c.grupo, c.litio) and filtro(c)]
    return acumular(partes) if partes else None


def sumas_de(eslabon: Eslabon, variante: str, subindice: str) -> Sumas | None:
    """Sumas de una variante. Donde no cambia nada, vale el cálculo principal."""
    if variante in FILTROS:
        return reunir(eslabon.escenarios[PRINCIPAL], subindice, FILTROS[variante])
    atomos = eslabon.escenarios.get(variante, eslabon.escenarios[PRINCIPAL])
    return reunir(atomos, subindice, lambda _: True)


COLUMNAS_ANUAL = {
    "variante": "VARCHAR", "subindice": "VARCHAR", "anio": "INTEGER", "parcial": "BOOLEAN",
    "laspeyres": "DOUBLE", "paasche": "DOUBLE", "fisher": "DOUBLE", "indice_cantidad": "DOUBLE",
    "indice_valor": "DOUBLE", "laspeyres_paasche": "DOUBLE", "marcado": "BOOLEAN",
    "efecto_valor_unitario": "DOUBLE", "efecto_cantidad": "DOUBLE", "celdas": "INTEGER",
    "ivu_encadenado": "DOUBLE", "cantidad_encadenada": "DOUBLE", "tornqvist": "DOUBLE",
    "montgomery_vartia": "DOUBLE",
}  # fmt: skip


def anual(eslabones: list[Eslabon], parametros: dict[str, Any]) -> Filas:
    """Eslabones e índices encadenados, con el año base igual al valor base.

    Si una variante deja un eslabón sin celdas, esa fila falta y la cadena de la
    variante queda vacía desde ese año.
    """
    lectura = parametros["lectura"]
    ultimo = parametros["periodo"]["anio_final"]
    incompleto = parametros["periodo"]["ultimo_mes_anio_final"] < 12
    registros: Filas = []
    for variante in [*VARIANTES, *COMPLEMENTOS]:
        for subindice in SUBINDICES:
            precio: float | None = parametros["ivu"]["valor_base"]
            cantidad = precio
            for eslabon in eslabones:
                sumas = sumas_de(eslabon, variante, subindice)
                if sumas is None:
                    if variante == PRINCIPAL:
                        raise AssertionError(f"{subindice}, {eslabon.actual}: sin celdas")
                    precio = cantidad = None
                    continue
                i = indice(sumas)
                razon = i.laspeyres / i.paasche
                marcado = not (
                    lectura["laspeyres_paasche_min"] <= razon <= lectura["laspeyres_paasche_max"]
                )
                if precio is not None and cantidad is not None:
                    precio, cantidad = precio * i.fisher, cantidad * i.cantidad
                efectos = (sumas.valor_unitario, sumas.cantidad)
                registros.append((
                    variante, subindice, eslabon.actual, incompleto and eslabon.actual == ultimo,
                    *i, razon, marcado, *(bennet(sumas) if variante == BENNET else efectos),
                    sumas.celdas, precio, cantidad, tornqvist(sumas), montgomery_vartia(sumas),
                ))  # fmt: skip
    return registros


COLUMNAS_DESCOMPOSICION = {
    "variante": "VARCHAR", "subindice": "VARCHAR", "anio": "INTEGER", "fob_anterior": "DOUBLE",
    "fob_actual": "DOUBLE", "variacion": "DOUBLE", "valor_unitario": "DOUBLE",
    "cantidad": "DOUBLE", "nuevos_discontinuados": "DOUBLE", "sin_celda_comparable": "DOUBLE",
    "registros_atipicos": "DOUBLE", "no_descomponible": "DOUBLE",
    "cobertura_anterior": "DOUBLE", "cobertura_actual": "DOUBLE",
}  # fmt: skip


def descomposicion(eslabones: list[Eslabon], directa: Eslabon | None = None) -> Filas:
    """Las seis partes de cada año. Deben sumar la variación observada.

    La comparación directa entre el primer año y el de la respuesta va como otra variante.
    """
    casos = [(PRINCIPAL, PRINCIPAL, eslabones), (TODOS, TODOS, eslabones)]
    if directa is not None:
        casos.append((DIRECTA, PRINCIPAL, [directa]))
    return [
        (nombre, *fila)
        for nombre, variante, usados in casos
        for fila in _descomposicion(usados, variante)
    ]


def _descomposicion(eslabones: list[Eslabon], variante: str) -> Filas:
    registros: Filas = []
    for subindice, dentro in SUBINDICES.items():
        for eslabon in eslabones:
            valores = {
                estado: [
                    math.fsum(v[i] for (g, lit, e), v in eslabon.partes[variante].items()
                              if e == estado and dentro(g, lit))
                    for i in (0, 1)
                ]
                for estado in ("pareada", *PARTES, "servicio")
            }  # fmt: skip
            v0, v1 = (math.fsum(v[i] for v in valores.values()) for i in (0, 1))
            sumas = sumas_de(eslabon, variante, subindice)
            assert sumas is not None
            cambios = {estado: b - a for estado, (a, b) in valores.items()}
            cambios["no descomponible"] += cambios["servicio"]
            partes = [sumas.valor_unitario, sumas.cantidad, *(cambios[p] for p in PARTES)]
            if not math.isclose(math.fsum(partes), v1 - v0, abs_tol=1):
                raise AssertionError(f"{subindice}, {eslabon.actual}: las partes no suman")
            bienes = [v - valores["servicio"][i] for i, v in enumerate((v0, v1))]
            cobertura = [valores["pareada"][i] / bienes[i] for i in (0, 1)]
            registros.append((subindice, eslabon.actual, v0, v1, v1 - v0, *partes, *cobertura))
    return registros


COLUMNAS_MENSUAL = {
    "variante": "VARCHAR", "subindice": "VARCHAR", "medida": "VARCHAR", "anio": "INTEGER", "mes": "INTEGER",
    "fisher": "DOUBLE", "indice_cantidad": "DOUBLE", "indice_valor": "DOUBLE",
    "laspeyres_paasche": "DOUBLE",
}  # fmt: skip


def _por_periodo(eslabones: list[Eslabon], variante: str, por_mes: str) -> dict[int, Atomos]:
    """Átomos de una variante con celdas mensuales en todos los eslabones."""
    return {e.actual: e.escenarios.get(por_mes, e.escenarios[variante]) for e in eslabones}


def _indice_de(partes: Iterable[tuple[Atomos, Callable[[Clave], bool]]], subindice: str) -> Any:
    sumas = [s for atomos, filtro in partes if (s := reunir(atomos, subindice, filtro))]
    return indice(acumular(sumas)) if sumas else None


def mensual(eslabones: list[Eslabon]) -> Filas:
    """Variación a 12 meses, por trimestre y año móvil. No se encadena por mes."""
    principal = _por_periodo(eslabones, PRINCIPAL, MENSUAL)
    normales = FILTROS[SIN_CELDAS]
    sin_celdas = {a: {c: s for c, s in v.items() if normales(c)} for a, v in principal.items()}
    todos = _por_periodo(eslabones, TODOS, TODOS_MENSUAL)
    return [
        (variante, *fila)
        for variante, atomos in ((PRINCIPAL, principal), (TODOS, todos), (SIN_CELDAS, sin_celdas))
        for fila in _mensual(atomos)
    ]


def _mensual(atomos: dict[int, Atomos]) -> Filas:
    registros: Filas = []

    def agregar(subindice: str, medida: str, anio: int, mes: int, i: Any) -> None:
        if i is not None:
            razon = i.laspeyres / i.paasche
            registros.append((subindice, medida, anio, mes, *i[2:], razon))

    for subindice in SUBINDICES:
        for anio, propios in atomos.items():
            ultimo = max(c.periodo for c in propios)
            for mes in range(1, ultimo + 1):
                este = _indice_de([(propios, lambda c, m=mes: c.periodo == m)], subindice)
                agregar(subindice, "12 meses", anio, mes, este)
                if mes % 3 == 0:
                    trimestre = _indice_de(
                        [(propios, lambda c, m=mes: m - 3 < c.periodo <= m)], subindice
                    )
                    agregar(subindice, "trimestre", anio, mes, trimestre)
                tramos = [(propios, lambda c, m=mes: c.periodo <= m)]
                if mes < 12:
                    if anio - 1 not in atomos:
                        continue
                    tramos.append((atomos[anio - 1], lambda c, m=mes: c.periodo > m))
                agregar(subindice, "año móvil", anio, mes, _indice_de(tramos, subindice))
    return registros


COLUMNAS_PRODUCTOS = {
    "anio": "INTEGER", "codigo": "VARCHAR", "categoria": "VARCHAR", "grupo": "VARCHAR",
    "fob_anterior": "DOUBLE", "fob_actual": "DOUBLE", "efecto_valor_unitario": "DOUBLE",
    "efecto_cantidad": "DOUBLE", "contribucion_fisher_parte": "DOUBLE",
    "contribucion_fisher_total": "DOUBLE",
}  # fmt: skip


def productos(eslabones: list[Eslabon]) -> Filas:
    """Aporte de cada código: en dólares y al Fisher de su parte y del total."""
    registros: Filas = []
    for eslabon in eslabones:
        totales = {n: sumas_de(eslabon, PRINCIPAL, n) for n in ("Total", "Total cobre", "No cobre")}
        for codigo, categoria, grupo, s in eslabon.productos:
            parte = totales["No cobre" if grupo == "No cobre" else "Total cobre"]
            total = totales["Total"]
            assert parte is not None and total is not None
            registros.append((
                eslabon.actual, codigo, categoria, grupo, s.v0, s.v1, s.valor_unitario,
                s.cantidad, contribucion(s, parte), contribucion(s, total),
            ))  # fmt: skip
    return registros


COLUMNAS_TABLERO = {
    "anio": "INTEGER", "producto": "VARCHAR", "variante": "VARCHAR", "fob_anterior": "DOUBLE",
    "fob_actual": "DOUBLE", "suma_laspeyres": "DOUBLE", "suma_paasche": "DOUBLE",
}  # fmt: skip


def tablero(eslabones: list[Eslabon]) -> Filas:
    """Las cuatro sumas del Fisher por año, producto y variante."""
    return [
        (e.actual, producto, variante, s.v0, s.v1, s.v0_r, s.v1_r)
        for e in eslabones
        for variante, producto, s in e.tablero
    ]


COLUMNAS_ROBUSTEZ = {
    "subindice": "VARCHAR", "tramo": "VARCHAR", "variante": "VARCHAR",
    "efecto_valor_unitario": "DOUBLE", "efecto_cantidad": "DOUBLE", "ivu": "DOUBLE",
    "cantidad": "DOUBLE", "misma_lectura": "BOOLEAN",
}  # fmt: skip


def lectura(valor_unitario: float, cantidad: float) -> tuple[bool, bool, bool]:
    """Signo de cada efecto y cuál es mayor en valor absoluto."""
    return valor_unitario > 0, cantidad > 0, abs(valor_unitario) > abs(cantidad)


def robustez(
    tabla_anual: Filas, parametros: dict[str, Any], directa: Eslabon | None = None
) -> Filas:
    """Compara cada variante con el cálculo principal, por año y acumulado."""
    respuesta = parametros["lectura"]["anio_respuesta"]
    inicio = parametros["ivu"]["anio_base"]
    acumulado = f"{inicio}–{respuesta}"
    valores: dict[tuple[str, str, str], list[tuple[float, float, float, float]]] = defaultdict(list)
    nombres = list(COLUMNAS_ANUAL)
    for registro in tabla_anual:
        f = dict(zip(nombres, registro, strict=True))
        dato = (f["efecto_valor_unitario"], f["efecto_cantidad"], f["fisher"], f["indice_cantidad"])
        if f["anio"] <= respuesta:
            valores[f["subindice"], acumulado, f["variante"]].append(dato)
        tramo = f"{f['anio'] - 1}–{f['anio']}"
        valores[f["subindice"], tramo, f["variante"]].append(dato)
    registros: Filas = []
    principales: dict[tuple[str, str], list[float]] = {}
    for (subindice, tramo, variante), datos in valores.items():
        efectos = [math.fsum(d[i] for d in datos) for i in (0, 1)]
        relativos = [math.prod(d[i] for d in datos) for i in (2, 3)]
        referencia = valores[subindice, tramo, PRINCIPAL]
        principal = [math.fsum(d[i] for d in referencia) for i in (0, 1)]
        principales[subindice, tramo] = principal
        if len(datos) < len(referencia):
            # Falta algún año: la variante no se puede comparar en este tramo.
            registros.append((subindice, tramo, variante, None, None, None, None, None))
            continue
        igual = lectura(*efectos) == lectura(*principal)
        registros.append((subindice, tramo, variante, *efectos, *relativos, igual))
    if directa is not None:
        for subindice in SUBINDICES:
            sumas = sumas_de(directa, PRINCIPAL, subindice)
            assert sumas is not None
            efectos = [sumas.valor_unitario, sumas.cantidad]
            i = indice(sumas)
            igual = lectura(*efectos) == lectura(*principales[subindice, acumulado])
            registros.append(
                (subindice, acumulado, DIRECTA, *efectos, i.fisher, i.cantidad, igual)
            )
    return registros


COLUMNAS_INFLUENCIA = {
    "subindice": "VARCHAR", "tipo": "VARCHAR", "excluido": "VARCHAR",
    "efecto_valor_unitario": "DOUBLE", "efecto_cantidad": "DOUBLE", "ivu": "DOUBLE",
    "cantidad": "DOUBLE", "misma_lectura": "BOOLEAN",
}  # fmt: skip
COBRES = ("Cobre refinado", "Concentrados de cobre", "Otro cobre")
SECTORES: dict[str, Callable[[str], bool]] = {
    "Total cobre": lambda producto: producto in COBRES,
    "No cobre": lambda producto: producto not in COBRES,
    "Total": lambda _: True,
}


def influencia(eslabones: list[Eslabon], parametros: dict[str, Any]) -> Filas:
    """Resultado acumulado al quitar un producto, o un año, a la vez."""
    usados = [e for e in eslabones if e.actual <= parametros["lectura"]["anio_respuesta"]]
    tablas = [{p: s for v, p, s in e.tablero if v == PRINCIPAL} for e in usados]
    registros: Filas = []
    for subindice, dentro in SECTORES.items():
        productos_ = sorted({p for tabla in tablas for p in tabla if dentro(p)})

        def calcular_sin(
            producto: str | None = None, anio: int | None = None, dentro: Any = dentro
        ) -> tuple[float, float, float, float]:
            sumas = [
                acumular(s for p, s in tabla.items() if dentro(p) and p != producto)
                for e, tabla in zip(usados, tablas, strict=True)
                if e.actual != anio
            ]
            i = [indice(s) for s in sumas]
            return (
                math.fsum(s.valor_unitario for s in sumas), math.fsum(s.cantidad for s in sumas),
                math.prod(x.fisher for x in i), math.prod(x.cantidad for x in i),
            )  # fmt: skip

        referencia = lectura(*calcular_sin()[:2])
        casos = [("producto", p, calcular_sin(producto=p)) for p in productos_]
        casos += [("año", str(e.actual), calcular_sin(anio=e.actual)) for e in usados]
        for tipo, excluido, resultado in casos:
            igual = lectura(*resultado[:2]) == referencia
            registros.append((subindice, tipo, excluido, *resultado, igual))
    return registros


COLUMNAS_DIRECTA = {
    "variante": "VARCHAR", "subindice": "VARCHAR", "ivu_encadenado": "DOUBLE",
    "ivu_directo": "DOUBLE", "distancia": "DOUBLE", "publicar_ambos": "BOOLEAN",
    "laspeyres_paasche_directo": "DOUBLE", "cobertura_anterior": "DOUBLE",
    "cobertura_actual": "DOUBLE",
}  # fmt: skip


def comparar_directa(tabla_anual: Filas, directa: Eslabon, parametros: dict[str, Any]) -> Filas:
    maximo = parametros["lectura"]["distancia_directa_max"]
    base_ = parametros["ivu"]["valor_base"]
    nombres = list(COLUMNAS_ANUAL)
    encadenado = {
        (f["variante"], f["subindice"]): f["ivu_encadenado"] / base_
        for f in (dict(zip(nombres, r, strict=True)) for r in tabla_anual)
        if f["variante"] in (PRINCIPAL, TODOS) and f["anio"] == directa.actual
    }
    registros: Filas = []
    for fila in descomposicion([directa]):
        variante, subindice, cobertura = fila[0], fila[1], fila[-2:]
        sumas = sumas_de(directa, variante, subindice)
        assert sumas is not None
        i = indice(sumas)
        distancia = encadenado[variante, subindice] / i.fisher - 1
        registros.append((
            variante, subindice, encadenado[variante, subindice], i.fisher, distancia,
            abs(distancia) > maximo, i.laspeyres / i.paasche, *cobertura,
        ))  # fmt: skip
    return registros


COLUMNAS_CONTRASTE = {
    "variante": "VARCHAR", "fuente": "VARCHAR", "subindice": "VARCHAR", "anio": "INTEGER", "periodo": "INTEGER",
    "propio": "DOUBLE", "externo": "DOUBLE",
}  # fmt: skip


def contrastes(
    tabla_mensual: Filas,
    precios: dict[tuple[int, int], float],
    central: dict[tuple[str, int, int], float],
) -> Filas:
    """Variación en 12 meses de este índice y de la serie externa."""
    registros: Filas = []
    for variante, subindice, medida, anio, mes, fisher, *_ in tabla_mensual:
        if medida == "12 meses" and subindice == "Cobre refinado":
            externo = precios[anio, mes] / precios[anio - 1, mes]
            fila = (variante, "Banco Mundial", subindice, anio, mes, fisher, externo)
            registros.append(fila)
        elif medida == "trimestre":
            t = mes // 3
            previo, actual = (central.get((subindice, a, t)) for a in (anio - 1, anio))
            if previo and actual:
                fila = (variante, "Banco Central", subindice, anio, t, fisher, actual / previo)
                registros.append(fila)
    return registros


def laspeyres_por_codigo(eslabones: list[Eslabon]) -> Filas:
    """Laspeyres trimestral por código, sin país ni celdas atípicas.

    Es la forma más cercana al índice del Banco Central. Tiene la misma forma que
    la tabla mensual, con el Laspeyres en el lugar del Fisher.
    """
    registros: Filas = []
    for eslabon in eslabones:
        # En los eslabones trimestrales, el período de no cobre es el trimestre y no el mes.
        atomos = eslabon.escenarios.get(SIN_PAIS_MENSUAL, eslabon.escenarios[SIN_PAIS])
        for subindice in SUBINDICES:
            for mes in range(3, max(c.periodo for c in atomos) + 1, 3):
                sumas = reunir(
                    atomos, subindice, lambda c, m=mes: m - 3 < c.periodo <= m and not c.atipico
                )
                if sumas:
                    i = indice(sumas)
                    registros.append((
                        "Laspeyres por código", subindice, "trimestre", eslabon.actual, mes,
                        i.laspeyres, i.valor / i.laspeyres, i.valor, i.laspeyres / i.paasche,
                    ))  # fmt: skip
    return registros


def resumir_contraste(registros: Filas) -> Filas:
    """Correlación y distancia media absoluta, en puntos porcentuales."""
    grupos: dict[tuple[str, str, str], list[tuple[float, float]]] = defaultdict(list)
    for variante, fuente, subindice, _, _, propio, externo in registros:
        grupos[fuente, subindice, variante].append((propio, externo))
    return [
        (
            *clave,
            len(pares),
            statistics.correlation(*zip(*pares, strict=True)),
            100 * statistics.fmean(abs(a - b) for a, b in pares),
            100 * statistics.fmean(a - b for a, b in pares),
        )
        for clave, pares in grupos.items()
    ]

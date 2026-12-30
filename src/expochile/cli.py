"""Comandos del proyecto: python -m expochile.cli <comando>."""

import argparse
import sys
from pathlib import Path
from typing import Any

import duckdb

from expochile import (
    atipicos,
    base,
    celdas,
    cobertura,
    cobre,
    concentrados,
    conciliacion,
    configuracion,
    descarga,
    esquemas,
    externas,
    indicadores,
    indices,
    informe,
    informe_indices,
    limpieza,
    referencias,
    resultados,
    tablero,
    validacion,
)
from expochile.enlaces import ErrorEnlaces

RAIZ = configuracion.RUTA_PARAMETROS.parents[1]
CRUDOS = RAIZ / "data" / "crudos"
MANIFIESTO = RAIZ / "manifest" / "descargas.csv"
FUENTES = RAIZ / "config" / "fuentes.toml"
ESQUEMAS = RAIZ / "config" / "esquemas.toml"
GRUPO_C = RAIZ / "config" / "grupo_c.toml"
EXTERNAS = RAIZ / "config" / "externas.toml"
MANIFIESTO_EXTERNAS = RAIZ / "manifest" / "externas.csv"
REFERENCIAS = RAIZ / "data" / "limpios" / "referencias"
SALIDAS = RAIZ / "data" / "limpios" / "salidas"
LIMITES = RAIZ / "data" / "limpios" / "limites.parquet"
INDICADORES = RAIZ / "data" / "indicadores"
PILOTO = RAIZ / "data" / "indicadores" / "piloto"
INDICES = RAIZ / "data" / "indicadores" / "indices"
SERIE = RAIZ / "data" / "indicadores" / "serie"
VALIDACION = RAIZ / "docs" / "validacion.md"
CONCILIACION = RAIZ / "docs" / "conciliacion.md"
DETALLE_INDICES = RAIZ / "docs" / "indices_detalle.md"
ATIPICOS = RAIZ / "docs" / "atipicos.md"
INFORME = RAIZ / "informe"
CONTRASTE = RAIZ / "contraste"


def descargar() -> None:
    parametros = configuracion.cargar()
    fuentes = descarga.cargar_fuentes(FUENTES)
    recursos = descarga.buscar_recursos(fuentes, parametros["periodo"]["anio_final"])
    print(f"{len(recursos)} archivos reconocidos en las páginas de Aduanas")
    cuenta = descarga.actualizar(recursos, CRUDOS, MANIFIESTO)
    print(", ".join(f"{estado}: {n}" for estado, n in cuenta.items()))
    verificar_esquemas()


def verificar_esquemas() -> None:
    config = esquemas.cargar(ESQUEMAS)
    rutas = descarga.rutas_vigentes(MANIFIESTO, CRUDOS)
    for clave in sorted(c for c in rutas if c.startswith("salidas_")):
        encabezado = esquemas.leer_encabezado(rutas[clave], config["formato"])
        nombre = esquemas.identificar(encabezado, config["esquemas"], clave)
        print(f"{clave}: esquema {nombre}, {len(encabezado)} columnas")


def construir_referencias() -> None:
    rutas = descarga.rutas_vigentes(MANIFIESTO, CRUDOS)
    for tabla, filas in referencias.construir(rutas, REFERENCIAS).items():
        print(f"{tabla}: {filas} filas")


def limpiar(anios: list[int]) -> list[tuple[Any, ...]]:
    """Limpia los años pedidos y devuelve año, regla, filas y FOB."""
    reglas: list[tuple[Any, ...]] = []
    parametros = configuracion.cargar()
    config = esquemas.cargar(ESQUEMAS)
    rutas = descarga.rutas_vigentes(MANIFIESTO, CRUDOS)
    registro = descarga.vigentes(descarga.leer_manifiesto(MANIFIESTO))
    periodo = parametros["periodo"]
    for anio in anios:
        clave = f"salidas_{anio}"
        meses = periodo["ultimo_mes_anio_final"] if anio == periodo["anio_final"] else 12
        destino = SALIDAS / f"{anio}.parquet"
        suma = registro[clave]["sha256"]
        informe = limpieza.limpiar(rutas[clave], anio, meses, config, suma, destino)
        casos = ", ".join(f"{c}: {n} filas y US$ {v / 1e6:.1f} MM" for c, (n, v) in informe.items())
        print(f"{clave}: {casos}")
        reglas += [(anio, caso, n, v) for caso, (n, v) in informe.items()]
    return reglas


def piloto() -> None:
    """Indicadores, validación, IVU y sensibilidad con los años del piloto.

    Es anterior a la regla de registros atípicos y se calcula sin ella.
    """
    parametros = atipicos.desactivar(configuracion.cargar())
    periodo = parametros["periodo"]
    actual, anterior = periodo["anio_piloto"], periodo["anio_comparacion_piloto"]
    sensible = periodo["anio_sensibilidad"]
    limpiar([sensible - 1, sensible, anterior, actual])
    if not (REFERENCIAS / "oficial_codigo.parquet").exists():
        construir_referencias()
    capitulos = base.cargar_capitulos_c(GRUPO_C)

    def conectar(anios: list[int]) -> Any:
        return base.conectar(parametros, [SALIDAS / f"{a}.parquet" for a in anios], REFERENCIAS)

    with conectar([anterior, actual]) as con:
        for nombre, filas in indicadores.calcular(con, PILOTO).items():
            print(f"{nombre}: {filas} filas")
        validacion.documentar(con, parametros["validacion"]["tolerancia_usd"], PILOTO / "validacion.md", "piloto")
        celdas.preparar(con, parametros, capitulos)
        celdas.construir(con, actual, resultados.ARCHIVO)
        celdas.revisar_criterios(con, parametros)
        base.guardar(con, "SELECT * FROM celdas_clasificadas ORDER BY ALL", PILOTO, "celdas")
        tablas = [
            ("ivu", resultados.COLUMNAS_INDICES, resultados.indices(con)),
            ("descomposicion", resultados.COLUMNAS_DESCOMPOSICION, resultados.descomposicion(con)),
        ]
        prueba = resultados.sensibilidad(con, actual, "anual", con_litio=True)
        with conectar([sensible - 1, sensible]) as otra:
            celdas.preparar(otra, parametros, capitulos)
            prueba += resultados.sensibilidad(otra, sensible, "mensual", con_litio=False)
        tablas.append(("sensibilidad", resultados.COLUMNAS_SENSIBILIDAD, prueba))
        for nombre, columnas, filas_tabla in tablas:
            resultados.cargar(con, f"t_{nombre}", columnas, filas_tabla)
            base.guardar(con, f"SELECT * FROM t_{nombre}", PILOTO, nombre)
            print(f"{nombre}: {len(filas_tabla)} filas")


def serie() -> None:
    """Limpieza, atípicos, indicadores, conciliación y cobertura, sin índices."""
    parametros = configuracion.cargar()
    anios = configuracion.anios(parametros)
    reglas = limpiar(anios)
    if not (REFERENCIAS / "oficial_codigo.parquet").exists():
        construir_referencias()
    capitulos = base.cargar_capitulos_c(GRUPO_C)
    tolerancia = parametros["validacion"]["tolerancia_usd"]

    def conectar(limites: Path | None) -> Any:
        # Con un solo hilo, las sumas dan los mismos decimales en cada corrida.
        rutas = [SALIDAS / f"{a}.parquet" for a in anios]
        return base.conectar(parametros, rutas, REFERENCIAS, {"threads": 1}, limites)

    with conectar(None) as con:
        celdas.preparar(con, parametros, capitulos)
        print(f"limites: {atipicos.calcular_limites(con, LIMITES)} filas")

    cobertura_total: list[tuple[Any, ...]] = []
    familias_total: list[tuple[Any, ...]] = []
    trabajos = [
        cobertura.Trabajo(parametros, capitulos, SALIDAS, REFERENCIAS, LIMITES, a)
        for a in anios[1:]
    ]
    for medida, familias in cobertura.medir_todos(trabajos):
        cobertura_total += medida
        familias_total += familias
    with conectar(LIMITES) as con:
        for nombre, filas in indicadores.calcular(con, SERIE).items():
            print(f"{nombre}: {filas} filas")
        for nombre, filas in atipicos.resumir(con, SERIE, ATIPICOS).items():
            print(f"{nombre}: {filas} filas")
        for nombre, valor in parametros["registros_inverosimiles"].items():
            celdas.fijar(con, nombre, valor)
        for nombre in ("inverosimiles", "totales_sin_inverosimiles"):
            print(f"{nombre}: {base.guardar(con, base.leer_sql(nombre), SERIE, nombre)} filas")
        validacion.documentar(con, tolerancia, VALIDACION, "serie")
        conciliacion.documentar(con, tolerancia, CONCILIACION)
        base.guardar(con, "SELECT * FROM conciliacion ORDER BY ALL", SERIE, "conciliacion")
        tablas = [
            ("reglas_limpieza", limpieza.COLUMNAS_REGLAS, reglas),
            ("cobertura", cobertura.COLUMNAS, cobertura_total),
            ("familias_arancel", cobertura.COLUMNAS_FAMILIAS, familias_total),
        ]
        for nombre, columnas, registros in tablas:
            resultados.cargar(con, f"t_{nombre}", columnas, registros)
            base.guardar(con, f"SELECT * FROM t_{nombre}", SERIE, nombre)
            print(f"{nombre}: {len(registros)} filas")
    minimo = parametros["ivu"]["criterios"]["cobertura_minima"]
    for escenario, eslabon, grupo, _, _, _, anterior, actual, *_ in cobertura_total:
        if escenario == cobertura.VIGENTE and grupo == "No cobre" and min(anterior, actual) < minimo:
            print(f"AVISO: {eslabon} cubre {min(anterior, actual):.1%} de no cobre")


def descargar_externas() -> None:
    config = descarga.cargar_fuentes(EXTERNAS)
    cuenta = externas.actualizar(config, CRUDOS, MANIFIESTO_EXTERNAS)
    print(", ".join(f"{estado}: {n}" for estado, n in cuenta.items()))


def calcular_indices() -> None:
    """Índices, descomposición, sensibilidad y contrastes de toda la serie."""
    parametros = configuracion.cargar()
    anios = configuracion.anios(parametros)
    necesarios = [LIMITES, REFERENCIAS / "oficial_codigo.parquet"]
    necesarios += [SALIDAS / f"{a}.parquet" for a in anios]
    if not all(ruta.exists() for ruta in necesarios):
        raise limpieza.ErrorLimpieza("Faltan datos limpios: ejecuta make serie")
    config = descarga.cargar_fuentes(EXTERNAS)
    precio, central = externas.cargar(config, CRUDOS, MANIFIESTO_EXTERNAS)
    precios = {(anio, mes): valor for anio, mes, valor in precio}
    capitulos = base.cargar_capitulos_c(GRUPO_C)
    inicio, respuesta = parametros["ivu"]["anio_base"], parametros["lectura"]["anio_respuesta"]
    pares = [*((a - 1, a) for a in anios if a > inicio), (inicio, respuesta)]
    trabajos = [
        indices.Trabajo(
            parametros, capitulos, SALIDAS, REFERENCIAS, LIMITES, anterior, actual, precios
        )
        for anterior, actual in pares
    ]
    *eslabones, directa = indices.calcular_todos(trabajos)
    anual = indices.anual(eslabones, parametros)
    mensual = indices.mensual(eslabones)
    rutas = [SALIDAS / f"{a}.parquet" for a in anios]
    with base.conectar(parametros, rutas, REFERENCIAS, base.UN_HILO, LIMITES) as con:
        cobre_mensual = cobre.comparar(con, precios, parametros["precio_cobre"])
    trimestral = {(serie, anio, t): valor for serie, anio, t, valor in central}
    tablas = {
        "anual": (indices.COLUMNAS_ANUAL, anual),
        "descomposicion": (
            indices.COLUMNAS_DESCOMPOSICION,
            indices.descomposicion(eslabones, directa),
        ),
        "mensual": (indices.COLUMNAS_MENSUAL, mensual),
        "productos": (indices.COLUMNAS_PRODUCTOS, indices.productos(eslabones)),
        "robustez": (indices.COLUMNAS_ROBUSTEZ, indices.robustez(anual, parametros, directa)),
        "influencia": (indices.COLUMNAS_INFLUENCIA, indices.influencia(eslabones, parametros)),
        "tablero_sumas": (indices.COLUMNAS_TABLERO, indices.tablero(eslabones)),
        "cobre_mensual": (cobre.COLUMNAS, cobre_mensual),
        "comparables": (
            externas.COLUMNAS_COMPARABLES,
            externas.comparables(config, parametros["periodo"], CRUDOS, MANIFIESTO_EXTERNAS),
        ),
        "directa": (
            indices.COLUMNAS_DIRECTA,
            indices.comparar_directa(anual, directa, parametros),
        ),
        "contrastes": (
            indices.COLUMNAS_CONTRASTE,
            indices.contrastes(
                [*mensual, *indices.laspeyres_por_codigo(eslabones)], precios, trimestral
            ),
        ),
    }
    with duckdb.connect(config={"threads": 1}) as con:
        for nombre, (columnas, filas) in tablas.items():
            base.guardar_filas(con, columnas, filas, INDICES, nombre)
            print(f"{nombre}: {len(filas)} filas")
    informe_indices.escribir(tablas, parametros, DETALLE_INDICES)


def preparar_informe() -> None:
    """Tablas publicables, cifras, cuadros y gráficos que usa Quarto."""
    comparables = tablero.cargar_comparables(EXTERNAS)
    parametros = configuracion.cargar()
    cambios = informe.preparar(
        parametros, INDICADORES, MANIFIESTO, INFORME, CONTRASTE, comparables
    )
    print(f"Tablas que cambiaron: {', '.join(cambios) if cambios else 'ninguna'}")


def contrastar_concentrados() -> None:
    """Reparto de la distancia de los concentrados con el índice del Banco Central."""
    parametros = configuracion.cargar()
    fin = parametros["lectura"]["anio_respuesta"]
    rutas = [SALIDAS / f"{a}.parquet" for a in configuracion.anios(parametros) if a <= fin]
    if not all(r.exists() for r in [LIMITES, REFERENCIAS / "oficial_codigo.parquet", *rutas]):
        raise limpieza.ErrorLimpieza("Faltan datos limpios: ejecuta make serie")
    if not all((INDICES / f"{t}.csv").exists() for t in ("cobre_mensual", "comparables")):
        raise concentrados.ErrorConcentrados("Faltan las series de contraste: ejecuta make indices")
    series = concentrados.leer_series(INDICES, CONTRASTE / "cochilco.csv", fin)
    with base.conectar(parametros, rutas, REFERENCIAS, base.UN_HILO, LIMITES) as con:
        filas, reparto = concentrados.calcular(con, fin, *series)
    concentrados.guardar(CONTRASTE / "concentrados.csv", concentrados.COLUMNAS, filas)
    concentrados.guardar(CONTRASTE / "reparto.csv", concentrados.COLUMNAS_REPARTO, reparto)
    print(f"concentrados: {len(filas)} filas\nreparto: {len(reparto)} filas")


COMANDOS = {
    "descargar": descargar,
    "esquemas": verificar_esquemas,
    "referencias": construir_referencias,
    "piloto": piloto,
    "serie": serie,
    "externas": descargar_externas,
    "indices": calcular_indices,
    "informe": preparar_informe,
    "concentrados": contrastar_concentrados,
}
ERRORES = (
    configuracion.ErrorConfiguracion,
    ErrorEnlaces,
    descarga.ErrorDescarga,
    esquemas.ErrorEsquema,
    limpieza.ErrorLimpieza,
    celdas.ErrorCriterio,
    referencias.ErrorReferencia,
    externas.ErrorExternas,
    concentrados.ErrorConcentrados,
    informe.ErrorInforme,
    tablero.ErrorTablero,
)


def main() -> int:
    analizador = argparse.ArgumentParser(prog="expochile")
    analizador.add_argument("comando", choices=COMANDOS)
    comando = analizador.parse_args().comando
    try:
        COMANDOS[comando]()
    except ERRORES as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

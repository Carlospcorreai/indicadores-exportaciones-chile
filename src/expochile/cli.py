"""Comandos del proyecto: python -m expochile.cli <comando>."""

import argparse
import sys
from typing import Any

from expochile import (
    base,
    celdas,
    configuracion,
    descarga,
    esquemas,
    indicadores,
    limpieza,
    referencias,
    resultados,
    validacion,
)
from expochile.enlaces import ErrorEnlaces

RAIZ = configuracion.RUTA_PARAMETROS.parents[1]
CRUDOS = RAIZ / "data" / "crudos"
MANIFIESTO = RAIZ / "manifest" / "descargas.csv"
FUENTES = RAIZ / "config" / "fuentes.toml"
ESQUEMAS = RAIZ / "config" / "esquemas.toml"
GRUPO_C = RAIZ / "config" / "grupo_c.toml"
REFERENCIAS = RAIZ / "data" / "limpios" / "referencias"
SALIDAS = RAIZ / "data" / "limpios" / "salidas"
PILOTO = RAIZ / "data" / "indicadores" / "piloto"
VALIDACION = RAIZ / "docs" / "validacion.md"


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


def limpiar(anios: list[int]) -> None:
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


def piloto() -> None:
    """Indicadores, validación, IVU y sensibilidad con los años del piloto."""
    parametros = configuracion.cargar()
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
        validacion.documentar(con, parametros["validacion"]["tolerancia_usd"], VALIDACION)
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


COMANDOS = {
    "descargar": descargar,
    "esquemas": verificar_esquemas,
    "referencias": construir_referencias,
    "piloto": piloto,
}
ERRORES = (
    configuracion.ErrorConfiguracion,
    ErrorEnlaces,
    descarga.ErrorDescarga,
    esquemas.ErrorEsquema,
    limpieza.ErrorLimpieza,
    celdas.ErrorCriterio,
    referencias.ErrorReferencia,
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

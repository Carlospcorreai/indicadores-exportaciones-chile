"""Comandos del proyecto: python -m expochile.cli <comando>."""

import argparse
import sys

from expochile import configuracion, descarga, esquemas, referencias
from expochile.enlaces import ErrorEnlaces

RAIZ = configuracion.RUTA_PARAMETROS.parents[1]
CRUDOS = RAIZ / "data" / "crudos"
MANIFIESTO = RAIZ / "manifest" / "descargas.csv"
FUENTES = RAIZ / "config" / "fuentes.toml"
ESQUEMAS = RAIZ / "config" / "esquemas.toml"
GRUPO_C = RAIZ / "config" / "grupo_c.toml"
REFERENCIAS = RAIZ / "data" / "limpios" / "referencias"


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


COMANDOS = {
    "descargar": descargar,
    "esquemas": verificar_esquemas,
    "referencias": construir_referencias,
}
ERRORES = (
    configuracion.ErrorConfiguracion,
    ErrorEnlaces,
    descarga.ErrorDescarga,
    esquemas.ErrorEsquema,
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

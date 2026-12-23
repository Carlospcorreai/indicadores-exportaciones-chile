"""Convierte cada archivo anual a un Parquet con nombres y tipos unificados."""

import os
import subprocess
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import duckdb

from expochile import esquemas

# Nombre en el proyecto: columna de Aduanas. Los códigos quedan como texto.
CODIGOS = {
    "aduana": "COD_ADUANA_TRAMITACION",
    "tipo_operacion": "COD_TIPO_OPERACION",
    "region": "COD_REGION_ORIGEN",
    "via_transporte": "COD_VIA_TRANSPORTE",
    "puerto_embarque": "COD_PUERTO_EMBARQUE",
    "puerto_desembarque": "COD_PUERTO_DESEMBARQUE",
    "pais": "COD_PAIS_DESTINO",
    "modalidad_venta": "COD_MODALIDAD_VENTA",
    "tipo_carga": "COD_TIPO_CARGA",
    "codigo": "ITEM_SA",
    "unidad": "COD_UNIDAD_MEDIDA",
    "moneda": "MONEDA",
    "clausula_venta": "CLAUSULA_VENTA",
}
MEDIDAS = {
    "fob_original": "FOB_US_DUSLEG",
    "fob": "FOBUS_AJUSTADO_IVV",
    "peso_bruto": "PESO_BRUTO_KG",
    "cantidad": "CANTIDAD_MERCANCIA",
}
# Parte de las filas que puede venir sin FOB. En 2012 son 13 de unas 300.000.
MAXIMO_SIN_FOB = 0.001
DIMENSIONES = ["anio", "mes", *CODIGOS]

COLUMNAS_REGLAS = {
    "anio": "INTEGER", "regla": "VARCHAR", "filas": "INTEGER", "fob_usd": "DOUBLE",
}  # fmt: skip


class ErrorLimpieza(RuntimeError):
    """El archivo no cumple una condición necesaria para usarlo."""


@contextmanager
def _csv(ruta: Path) -> Iterator[Path]:
    """Entrega el CSV; si está comprimido, lo extrae en una carpeta temporal."""
    if ruta.suffix.lower() == ".csv":
        yield ruta
        return
    esquemas.miembro_csv(ruta)
    with tempfile.TemporaryDirectory() as carpeta:
        destino = Path(carpeta) / "salidas.csv"
        with destino.open("wb") as archivo:
            subprocess.run(["bsdtar", "-xOf", ruta], stdout=archivo, check=True)
        yield destino


def limpiar(
    ruta: Path, anio: int, meses: int, config: dict[str, Any], sha256: str, destino: Path
) -> dict[str, Any]:
    """Escribe el Parquet de un año, reemplaza el anterior e informa cada regla."""
    formato = config["formato"]
    encabezado = esquemas.leer_encabezado(ruta, formato)
    esquemas.identificar(encabezado, config["esquemas"], ruta.name)
    # Se renombra por equivalencia; la posición de cada columna no importa.
    columnas = {config["equivalencias"].get(c, c): c for c in encabezado}

    def texto(origen: str) -> str:
        return f"nullif(trim(\"{columnas[origen]}\"), '')"

    def numero(origen: str) -> str:
        return f"CAST(replace({texto(origen)}, '{formato['separador_decimal']}', '.') AS DOUBLE)"

    seleccion = [f"CAST({texto('PERIODO')} AS INTEGER) AS anio"]
    seleccion.append(f"CAST({texto('MES')} AS INTEGER) AS mes")
    seleccion += [f"{texto(origen)} AS {nombre}" for nombre, origen in CODIGOS.items()]
    seleccion += [f"{numero(origen)} AS {nombre}" for nombre, origen in MEDIDAS.items()]

    with _csv(ruta) as csv, duckdb.connect() as con:
        origen = con.read_csv(
            str(csv), delimiter=formato["separador"], quotechar='"', header=True,
            all_varchar=True,
        )  # fmt: skip
        con.register("origen", origen)
        try:
            con.execute(f"CREATE TABLE salidas AS SELECT {', '.join(seleccion)} FROM origen")
        except duckdb.ConversionException as error:
            raise ErrorLimpieza(f"{ruta.name}: valor numérico no válido: {error}") from error
        informe = _revisar(con, anio, meses, ruta.name)
        destino.parent.mkdir(parents=True, exist_ok=True)
        parcial = destino.with_suffix(".parcial")
        con.sql(f"SELECT *, '{sha256}' AS sha256_origen FROM salidas").write_parquet(str(parcial))
        os.replace(parcial, destino)
    return informe


def _uno(con: duckdb.DuckDBPyConnection, consulta: str) -> tuple[Any, ...]:
    return con.execute(consulta).fetchall()[0]


def _revisar(con: duckdb.DuckDBPyConnection, anio: int, meses: int, nombre: str) -> dict[str, Any]:
    """Detiene el proceso ante un error y cuenta los casos que se conservan."""
    encontrados = con.execute("SELECT DISTINCT anio, mes FROM salidas ORDER BY ALL").fetchall()
    if encontrados != [(anio, mes) for mes in range(1, meses + 1)]:
        nuevo = len(encontrados)
        if nuevo > meses and encontrados == [(anio, mes) for mes in range(1, nuevo + 1)]:
            raise ErrorLimpieza(
                f"Aduanas ya publica el mes {nuevo} de {anio}: cambia ultimo_mes_anio_final "
                f"de {meses} a {nuevo} en config/parametros.toml y repite"
            )
        raise ErrorLimpieza(f"{nombre}: años o meses inesperados: {encontrados}")
    vacias = f"coalesce({', '.join(MEDIDAS)}) IS NULL"
    nulos = f"(fob IS NULL OR fob_original IS NULL) AND NOT ({vacias})"
    sin_valor, total = _uno(con, f"SELECT count(*) FILTER ({nulos}), count(*) FROM salidas")
    if sin_valor > MAXIMO_SIN_FOB * total:
        raise ErrorLimpieza(f"{nombre}: {sin_valor} filas sin valor FOB")
    # Sin código arancelario no se puede saber si dos filas describen lo mismo.
    dimensiones = ", ".join(DIMENSIONES)
    filas, unicas = _uno(
        con,
        f"""
        WITH con_codigo AS (SELECT {dimensiones} FROM salidas WHERE codigo IS NOT NULL)
        SELECT (SELECT count(*) FROM con_codigo),
            (SELECT count(*) FROM (SELECT DISTINCT * FROM con_codigo))
        """,
    )
    if filas != unicas:
        raise ErrorLimpieza(f"{nombre}: {filas - unicas} filas repiten las 15 dimensiones")
    casos = {
        "total": "true",
        "sin_medidas": vacias,
        "sin_fob": nulos,
        "codigo_vacio": "codigo IS NULL",
        "codigo_no_valido": "NOT regexp_full_match(codigo, '[0-9]{8}')",
        "pais_vacio": "pais IS NULL",
        "region_vacia": "region IS NULL",
        "fob_negativo": "fob < 0",
        "sin_cantidad": "coalesce(cantidad, 0) <= 0",
        "sin_peso": "coalesce(peso_bruto, 0) <= 0",
    }
    return {
        caso: _uno(con, f"SELECT count(*), coalesce(fsum(fob), 0) FROM salidas WHERE {condicion}")
        for caso, condicion in casos.items()
    }

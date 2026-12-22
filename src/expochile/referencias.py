"""Convierte a Parquet las tablas de códigos, clasificadores, correlaciones
y cifras oficiales de Aduanas."""

import csv
import os
import re
import tempfile
from collections.abc import Iterable, Iterator
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import duckdb
import openpyxl

Filas = list[tuple[Any, ...]]

MESES = {
    nombre: numero
    for numero, nombre in enumerate(
        "enero febrero marzo abril mayo junio julio agosto septiembre "
        "octubre noviembre diciembre".split(),
        start=1,
    )
}
# Hoja de la tabla de códigos: (tabla, columnas que se conservan, en su orden)
CATALOGOS = {
    "Aduanas": ("dim_aduana", ["codigo", "nombre"]),
    "Tipos de Operación": (
        "dim_tipo_operacion",
        ["codigo", "nombre", "nombre_a_consignar", "ingreso_salida", "operacion"],
    ),
    "Países": ("dim_pais", ["codigo", "nombre", "continente"]),
    "Puertos": ("dim_puerto", ["codigo", "nombre", "tipo", "cod_pais", "pais", "zona"]),
    "Tipos de Carga": ("dim_tipo_carga", ["codigo", "nombre", "descripcion"]),
    "Vías de Transporte": ("dim_via_transporte", ["codigo", "nombre"]),
    "Modalidades de Venta": ("dim_modalidad_venta", ["codigo", "nombre", "descripcion"]),
    "Regiones": ("dim_region", ["codigo", "nombre"]),
    "Unidades de Medida": ("dim_unidad_medida", ["codigo", "sigla", "nombre"]),
    "Moneda": ("dim_moneda", ["codigo", "nombre", "pais"]),
    "Cláusulas de Compra Venta": ("dim_clausula_venta", ["codigo", "nombre", "sigla"]),
}
COLUMNAS_OFICIAL = {
    "medida": "VARCHAR",
    "frecuencia": "VARCHAR",
    "anio": "INTEGER",
    "mes": "INTEGER",
    "fila": "INTEGER",
    "concepto": "VARCHAR",
    "valor": "DOUBLE",
}


class ErrorReferencia(RuntimeError):
    """Una planilla de Aduanas no tiene la estructura esperada."""


def _hoja(ruta: Path, nombre: str | int = 0) -> Filas:
    libro = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
    try:
        hoja = libro.worksheets[nombre] if isinstance(nombre, int) else libro[nombre]
        return list(hoja.iter_rows(values_only=True))
    except KeyError as error:
        raise ErrorReferencia(f"{ruta.name}: falta la hoja {nombre}") from error
    finally:
        libro.close()


def _texto(valor: Any) -> str:
    return "" if valor is None else " ".join(str(valor).split())


def codigo_arancelario(valor: Any) -> str | None:
    """'0303.8961' o '03038961' a '03038961'; None si no es un código."""
    coincide = re.fullmatch(r"(\d{4})\.?(\d{4})", _texto(valor))
    return coincide[1] + coincide[2] if coincide else None


def leer_catalogo(filas: Filas, columnas: list[str], nombre: str) -> Filas:
    """Filas bajo el encabezado, hasta la primera sin código."""
    limpias = [tuple(_texto(v) for v in fila) for fila in filas]
    for numero, fila in enumerate(limpias):
        inicio = next((i for i, v in enumerate(fila) if v), None)
        if inicio is not None and re.match(r"(COD_|CL_|MONEDA$)", fila[inicio]):
            break
    else:
        raise ErrorReferencia(f"{nombre}: no se encontró el encabezado")
    datos = []
    for fila in limpias[numero + 1 :]:
        corte = fila[inicio : inicio + len(columnas)]
        if not corte or not corte[0]:
            break
        datos.append(corte + ("",) * (len(columnas) - len(corte)))
    codigos = [d[0] for d in datos]
    if not datos or len(set(codigos)) != len(codigos):
        raise ErrorReferencia(f"{nombre}: catálogo vacío o con códigos repetidos")
    return datos


def leer_clasificador(filas: Filas, version: int) -> Filas:
    encabezado = [_texto(v) for v in filas[0]]
    esperado = ["ARANCEL", "MINER/NOMINER", "NIVEL 1 EXPORT V2", "NIVEL 2 EXPORT V2"]
    if any(c not in encabezado for c in esperado):
        raise ErrorReferencia(f"clasificador {version}: encabezado {encabezado}")
    posiciones = [encabezado.index(c) for c in esperado]
    datos = []
    for fila in filas[1:]:
        codigo = codigo_arancelario(fila[posiciones[0]])
        if codigo:
            datos.append((version, codigo, *(_texto(fila[p]) for p in posiciones[1:])))
    if len({d[1] for d in datos}) != len(datos):
        raise ErrorReferencia(f"clasificador {version}: códigos repetidos")
    return datos


def leer_correlacion(filas: Filas, origen: int, destino: int, col_a: int, col_b: int) -> Filas:
    """Pares de códigos. Si un lado es una explicación, el código queda vacío
    y el texto pasa a la columna nota."""
    pares: dict[tuple[Any, ...], None] = {}
    for fila in filas:
        a, b = (_texto(fila[c]) if c < len(fila) else "" for c in (col_a, col_b))
        codigo_a, codigo_b = codigo_arancelario(a), codigo_arancelario(b)
        if not (codigo_a or codigo_b):
            continue
        nota = " ".join(t for t, c in ((a, codigo_a), (b, codigo_b)) if not c)
        pares[(origen, destino, codigo_a or "", codigo_b or "", nota)] = None
    if not pares:
        raise ErrorReferencia(f"correlación {origen}-{destino}: sin códigos")
    return list(pares)


def _periodo(valor: Any) -> tuple[int, int | None] | None:
    """2024 a (2024, None); 'Enero - 2024' a (2024, 1)."""
    texto = _texto(valor).lower()
    if re.fullmatch(r"20\d\d", texto):
        return int(texto), None
    coincide = re.fullmatch(r"([a-z]+) ?- ?(20\d\d)", texto)
    if coincide and coincide[1] in MESES:
        return int(coincide[2]), MESES[coincide[1]]
    return None


def leer_oficial(filas: Filas, medida: str, frecuencia: str, nombre: str) -> tuple[Filas, Filas]:
    """Devuelve (detalle, totales) en formato largo."""
    for numero, fila in enumerate(filas):
        periodos = {i: p for i, v in enumerate(fila) if (p := _periodo(v))}
        if len(periodos) >= 2:
            break
    else:
        raise ErrorReferencia(f"{nombre}: no se encontró la fila de períodos")
    if any((mes is None) != (frecuencia == "anual") for _, mes in periodos.values()):
        raise ErrorReferencia(f"{nombre}: los períodos no son de frecuencia {frecuencia}")
    primera = min(periodos)
    detalle: Filas = []
    totales: Filas = []
    for posicion, fila in enumerate(filas[numero + 1 :], start=1):
        conceptos = [_texto(v) for v in fila[:primera] if _texto(v)]
        if not conceptos or not any(isinstance(fila[i], (int, float)) for i in periodos):
            continue
        es_total = conceptos[0].lower() in ("total", "total general")
        for i, (anio, mes) in periodos.items():
            registro = (medida, frecuencia, anio, mes, posicion, conceptos[0], fila[i] or 0)
            (totales if es_total else detalle).append(registro)
        if es_total:
            return detalle, totales
    raise ErrorReferencia(f"{nombre}: no se encontró la fila de total")


def revisar_suma(detalle: Filas, totales: Filas, nombre: str) -> None:
    """La suma de los códigos debe reproducir el total de la propia planilla."""
    sumas: dict[tuple[Any, ...], float] = {}
    for registro in detalle:
        sumas[registro[2:4]] = sumas.get(registro[2:4], 0.0) + registro[6]
    for registro in totales:
        if abs(sumas.get(registro[2:4], 0.0) - registro[6]) > 1:
            raise ErrorReferencia(f"{nombre}: el detalle no suma el total en {registro[2:4]}")


def _oficial(tarea: tuple[str, Path]) -> tuple[Filas, Filas]:
    clave, ruta = tarea
    tipo, medida, frecuencia = clave.split("_")[:3]
    detalle, totales = leer_oficial(_hoja(ruta), medida, frecuencia, clave)
    if tipo == "codigo":
        # Las filas sin código arancelario se conservan con su texto original.
        revisar_suma(detalle, totales, clave)
    return detalle, totales


def _escribir(destino: Path, columnas: dict[str, str], filas: Iterable[tuple[Any, ...]]) -> int:
    """Escribe un Parquet pasando por un CSV temporal, más rápido que insertar."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    parcial = destino.with_suffix(".parcial")
    with tempfile.TemporaryDirectory() as carpeta:
        ruta = Path(carpeta) / "filas.csv"
        with ruta.open("w", encoding="utf-8", newline="") as archivo:
            csv.writer(archivo).writerows(filas)
        with duckdb.connect() as con:
            relacion = con.read_csv(
                str(ruta), columns=columnas, header=False, delimiter=",", quotechar='"',
                escapechar='"',
            )  # fmt: skip
            relacion.write_parquet(str(parcial))
            cantidad = con.read_parquet(str(parcial)).count("*").fetchall()
    os.replace(parcial, destino)
    return int(cantidad[0][0])


def _tablas(rutas: dict[str, Path]) -> Iterator[tuple[str, dict[str, str], Filas]]:
    for hoja, (tabla, columnas) in CATALOGOS.items():
        filas = leer_catalogo(_hoja(rutas["tabla_codigos"], hoja), columnas, hoja)
        yield tabla, dict.fromkeys(columnas, "VARCHAR"), filas

    productos: Filas = []
    for version in (2012, 2017, 2022):
        productos += leer_clasificador(_hoja(rutas[f"clasificador_{version}"]), version)
    columnas_producto = {
        "version": "INTEGER", "codigo": "VARCHAR", "minero": "VARCHAR",
        "nivel_1": "VARCHAR", "nivel_2": "VARCHAR",
    }  # fmt: skip
    yield "dim_producto", columnas_producto, productos

    triple = _hoja(rutas["correlacion_2012_2017_2020"])
    correlaciones = leer_correlacion(triple, 2012, 2017, 0, 1)
    correlaciones += leer_correlacion(triple, 2017, 2020, 1, 2)
    correlaciones += leer_correlacion(
        _hoja(rutas["correlacion_2017_2022"], "2017-2022"), 2017, 2022, 0, 1
    )
    columnas_correlacion = {
        "version_origen": "INTEGER", "version_destino": "INTEGER",
        "codigo_origen": "VARCHAR", "codigo_destino": "VARCHAR", "nota": "VARCHAR",
    }  # fmt: skip
    yield "correlacion_arancel", columnas_correlacion, correlaciones

    with ProcessPoolExecutor(max_workers=4) as grupo:
        for tipo in ("codigo", "producto"):
            tareas = sorted((c, r) for c, r in rutas.items() if c.startswith(f"{tipo}_"))
            resultados = list(grupo.map(_oficial, tareas))
            for sufijo, parte in (("", 0), ("_total", 1)):
                filas = [fila for resultado in resultados for fila in resultado[parte]]
                yield f"oficial_{tipo}{sufijo}", COLUMNAS_OFICIAL, filas


def construir(rutas: dict[str, Path], destino: Path) -> dict[str, int]:
    """Escribe todas las tablas y devuelve la cantidad de filas de cada una."""
    return {
        tabla: _escribir(destino / f"{tabla}.parquet", columnas, filas)
        for tabla, columnas, filas in _tablas(rutas)
    }

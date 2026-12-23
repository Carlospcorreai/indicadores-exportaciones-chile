"""Escribe docs/indices_detalle.md con las tablas de la serie de índices."""

import math
from pathlib import Path
from typing import Any

from expochile import indices
from expochile.validacion import _mm, _n, _pct, _tabla

Tablas = dict[str, tuple[dict[str, str], list[tuple[Any, ...]]]]
PRODUCTOS = 8
FORMULAS = {
    "Fisher": "fisher", "Törnqvist": "tornqvist", "Montgomery–Vartia": "montgomery_vartia",
}  # fmt: skip


def escribir(tablas: Tablas, parametros: dict[str, Any], destino: Path) -> None:
    datos = {
        nombre: [dict(zip(columnas, fila, strict=True)) for fila in filas]
        for nombre, (columnas, filas) in tablas.items()
    }
    respuesta = parametros["lectura"]["anio_respuesta"]
    inicio = parametros["ivu"]["anio_base"]
    acumulado = f"{inicio}–{respuesta}"
    por_variante = {
        variante: {
            (f["subindice"], f["anio"]): f for f in datos["anual"] if f["variante"] == variante
        }
        for variante in (indices.PRINCIPAL, indices.TODOS, indices.SIN_CELDAS)
    }
    principal = por_variante[indices.PRINCIPAL]
    anios = sorted({anio for _, anio in principal})
    nombres = list(indices.SUBINDICES)
    externos = indices.resumir_contraste(tablas["contrastes"][1])

    def rotulo(anio: int) -> str:
        return f"{anio} (parcial)" if principal["Total", anio]["parcial"] else str(anio)

    def cadena(campo: str, variante: str) -> str:
        tabla = por_variante[variante]
        filas = [[inicio, *(["100,0"] * len(nombres))]]
        filas += [[rotulo(a), *(_n(tabla[n, a][campo], 1) for n in nombres)] for a in anios]
        return _tabla(["Año", *nombres], filas)

    def filas_dolares(variante: str, subindice: str) -> list[dict[str, Any]]:
        return [f for f in datos["descomposicion"]
                if f["variante"] == variante and f["subindice"] == subindice]  # fmt: skip

    campos = ["variacion", "valor_unitario", "cantidad", "nuevos_discontinuados",
              "sin_celda_comparable", "registros_atipicos", "no_descomponible"]  # fmt: skip
    encabezado = ["Variación", "Valor unitario", "Cantidad", "Nuevos o discontinuados",
                  "Sin celda comparable", "Registros atípicos", "No descomponible"]  # fmt: skip
    dolares, resumen = [], []
    for nombre in ("Total cobre", "No cobre", "Total"):
        filas = filas_dolares(indices.PRINCIPAL, nombre)
        cuerpo = [[rotulo(f["anio"]), *(_mm(f[c]) for c in campos)] for f in filas]
        suma = [_mm(sum(f[c] for f in filas if f["anio"] <= respuesta)) for c in campos]
        cuerpo.append([f"**{acumulado}**", *(f"**{valor}**" for valor in suma)])
        dolares += [f"### {nombre}\n", _tabla(["Año", *encabezado], cuerpo)]
        for variante in (indices.PRINCIPAL, indices.TODOS, indices.DIRECTA):
            usadas = [f for f in filas_dolares(variante, nombre) if f["anio"] <= respuesta]
            resumen.append([nombre, variante, *(_mm(sum(f[c] for f in usadas)) for c in campos)])

    robustez = [f for f in datos["robustez"] if f["tramo"] == acumulado]
    marcados = [f for f in principal.values() if f["marcado"]]
    orden = {}
    for f in datos["productos"]:
        if f["anio"] <= respuesta:
            previo = orden.setdefault(f["categoria"], [0.0, 0.0])
            previo[0] += f["efecto_valor_unitario"]
            previo[1] += f["efecto_cantidad"]
    lp = "laspeyres_paasche"
    texto = [
        "# Detalle de los índices 2012–2026\n",
        "Generado por `make indices`. La interpretación está en "
        "[`indices_2012_2026.md`](indices_2012_2026.md). Montos en US$ MM corrientes. "
        "El último año compara solo los meses disponibles y es provisorio. El cálculo principal "
        "excluye los registros atípicos ([`atipicos.md`](atipicos.md)).\n",
        "## Índice de valor unitario encadenado\n",
        f"Fisher, {inicio} = 100.\n",
        cadena("ivu_encadenado", indices.PRINCIPAL),
        "## Índice de valor unitario con todos los registros\n",
        "El cálculo publicado antes de la regla de registros atípicos.\n",
        cadena("ivu_encadenado", indices.TODOS),
        "## Índice de valor unitario sin celdas atípicas\n",
        "Excluye además las celdas marcadas como atípicas. La sección 12 de la metodología "
        "pide leerlo en los años en que Laspeyres y Paasche se alejan.\n",
        cadena("ivu_encadenado", indices.SIN_CELDAS),
        "## Índice de cantidad encadenado\n",
        f"Implícito en el Fisher, sobre celdas comparables, {inicio} = 100.\n",
        cadena("cantidad_encadenada", indices.PRINCIPAL),
        "## Índice de cantidad con todos los registros\n",
        cadena("cantidad_encadenada", indices.TODOS),
        "## Índice de cantidad sin celdas atípicas\n",
        cadena("cantidad_encadenada", indices.SIN_CELDAS),
        "## Eslabones de valor unitario\n",
        _tabla(["Año", *nombres],
               ([rotulo(a), *(_n(principal[n, a]["fisher"], 3) for n in nombres)] for a in anios)),
        "## Descomposición en dólares\n",
        *dolares,
        f"### Resumen {acumulado}\n",
        "Los dos primeros cálculos suman los eslabones anuales. La comparación directa usa solo "
        "los dos años extremos.\n",
        _tabla(["Subíndice", "Cálculo", *encabezado], resumen),
        "## Efecto de la regla de registros atípicos en la calidad del índice\n",
        "Controles de la sección 9 de la metodología. Laspeyres y Paasche se marcan si su razón "
        f"sale de {_n(parametros['lectura']['laspeyres_paasche_min'], 2)}–"
        f"{_n(parametros['lectura']['laspeyres_paasche_max'], 2)}. Los índices acumulados son "
        f"{acumulado}, con {inicio} = 100. Montgomery–Vartia es el índice coherente con la "
        "descomposición LMDI.\n",
        _tabla(["Control", "Subíndice", "Con todos los registros", "Principal",
                "Sin celdas atípicas"],
               _calidad(por_variante, datos["directa"], externos)),
        "## Años con Laspeyres y Paasche distantes\n",
        _tabla(
            ["Subíndice", "Año", "Laspeyres", "Paasche", "Razón", "Fisher",
             "Fisher sin celdas atípicas", "Razón sin celdas atípicas", "Fisher con todos",
             "Razón con todos"],
            ([f["subindice"], f["anio"], _n(f["laspeyres"], 3), _n(f["paasche"], 3),
              _n(f[lp], 3), _n(f["fisher"], 3),
              *(_n(por_variante[v][f["subindice"], f["anio"]][c], 3)
                for v in (indices.SIN_CELDAS, indices.TODOS) for c in ("fisher", lp))]
             for f in marcados),
        ),
        f"## Variantes, {acumulado}\n",
        "Los efectos suman los años. \"Sí\" indica que se mantienen el signo de cada efecto y "
        "cuál es mayor; \"sin celdas\", que la variante deja algún año sin datos. Los cátodos por país y el FOB original se informan y no cuentan para la robustez.\n",
        _tabla(
            ["Subíndice", "Variante", "Valor unitario", "Cantidad", "IVU", "Índice de cantidad",
             "Misma lectura"],
            ([f["subindice"], f["variante"], *_variante(f)] for f in robustez),
        ),
        "## Lectura de cada año\n",
        "Variantes que cambian el signo de un efecto o cuál de los dos es mayor.\n",
        _tabla(["Subíndice", "Años", "Variantes que cambian la lectura"], _cambios(datos["robustez"])),
        f"## Influencia de cada producto y de cada año, {acumulado}\n",
        "Resultado al quitar uno a la vez. Se muestran todos los años y, de los productos, los "
        f"{PRODUCTOS} que más mueven la diferencia entre ambos efectos y los que cambian la "
        "lectura.\n",
        _tabla(
            ["Subíndice", "Se quita", "Valor unitario", "Cantidad", "IVU", "Índice de cantidad",
             "Misma lectura"],
            ([f["subindice"], f["excluido"], *_variante(f)]
             for f in _influyentes(datos["influencia"], robustez)),
        ),
        f"## Encadenado contra comparación directa, {acumulado}\n",
        _tabla(
            ["Cálculo", "Subíndice", "Encadenado", "Directo", "Distancia", "Publicar ambos",
             "Laspeyres/Paasche directo", f"Cobertura {inicio}", f"Cobertura {respuesta}"],
            ([f["variante"], f["subindice"], _n(100 * f["ivu_encadenado"], 1),
              _n(100 * f["ivu_directo"], 1), _pct(f["distancia"]),
              "Sí" if f["publicar_ambos"] else "No", _n(f["laspeyres_paasche_directo"], 3),
              _pct(f["cobertura_anterior"]), _pct(f["cobertura_actual"])]
             for f in datos["directa"]),
        ),
        "## Contraste externo\n",
        "Variaciones en 12 meses. La distancia es propio menos externo, en puntos porcentuales. "
        "El Laspeyres por código no separa por país ni incluye celdas atípicas.\n",
        _tabla(
            ["Fuente", "Subíndice", "Variante", "Períodos", "Correlación", "Distancia media absoluta",
             "Distancia media"],
            ([a, b, v, n, _n(c, 3), _n(d, 1), _n(e, 1)] for a, b, v, n, c, d, e in externos),
        ),
        f"## Categorías que más aportan, {acumulado}\n",
        "Suma de los efectos anuales en celdas comparables.\n",
        *(
            parte
            for i, titulo in enumerate(("valor unitario", "cantidad"))
            for parte in (
                f"### Efecto {titulo}\n",
                _tabla(
                    ["Categoría", "Valor unitario", "Cantidad"],
                    ([c, _mm(v[0]), _mm(v[1])]
                     for c, v in sorted(orden.items(), key=lambda x: -abs(x[1][i]))[:PRODUCTOS]),
                ),
            )
        ),
    ]  # fmt: skip
    destino.write_text("\n".join(texto).rstrip() + "\n", encoding="utf-8")


def _calidad(
    por_variante: dict[str, dict[tuple[str, int], dict[str, Any]]],
    directa: list[dict[str, Any]],
    externos: list[tuple[Any, ...]],
) -> list[list[Any]]:
    """Controles que no dependen de si domina el precio o la cantidad."""
    variantes = (indices.TODOS, indices.PRINCIPAL, indices.SIN_CELDAS)
    filas: list[list[Any]] = []
    for subindice in ("Total cobre", "No cobre", "Total"):
        casos = [[f for (s, _), f in por_variante[v].items() if s == subindice] for v in variantes]
        filas.append([
            "Eslabones marcados por Laspeyres y Paasche", subindice,
            *(f"{sum(f['marcado'] for f in c)} de {len(c)}" for c in casos),
        ])  # fmt: skip
        filas.append([
            "Mayor alejamiento de Laspeyres/Paasche", subindice,
            *(_n(max((f["laspeyres_paasche"] for f in c), key=lambda r: abs(math.log(r))), 3)
              for c in casos),
        ])  # fmt: skip
        for nombre, campo in FORMULAS.items():
            filas.append([
                f"Índice de valor unitario acumulado, {nombre}", subindice,
                *(_n(100 * math.prod(f[campo] for f in c if not f["parcial"]), 1) for c in casos),
            ])  # fmt: skip
        distancias = {f["variante"]: f["distancia"] for f in directa if f["subindice"] == subindice}
        filas.append([
            "Distancia entre encadenado y directo", subindice,
            *(_pct(distancias[v]) if v in distancias else "" for v in variantes),
        ])  # fmt: skip
    contraste = {(a, b, v): (c, d) for a, b, v, _, c, d, _ in externos}
    for fuente, subindice in dict.fromkeys((a, b) for a, b, *_ in externos):
        pares = [contraste.get((fuente, subindice, v)) for v in variantes]
        filas.append([f"Correlación, {fuente}", subindice, *(_n(p[0], 3) if p else "" for p in pares)])
        filas.append([
            f"Distancia media absoluta, {fuente} (pp)", subindice,
            *(_n(p[1], 1) if p else "" for p in pares),
        ])  # fmt: skip
    return filas


def _influyentes(
    influencia: list[dict[str, Any]], robustez: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    filas = []
    for principal in (f for f in robustez if f["variante"] == indices.PRINCIPAL):
        propias = [f for f in influencia if f["subindice"] == principal["subindice"]]

        def diferencia(f: dict[str, Any]) -> float:
            return float(f["efecto_cantidad"] - f["efecto_valor_unitario"])

        base = diferencia(principal)
        productos = [f for f in propias if f["tipo"] == "producto"]
        productos.sort(key=lambda f: -abs(diferencia(f) - base))
        filas += [f for i, f in enumerate(productos) if i < PRODUCTOS or not f["misma_lectura"]]
        filas += [f for f in propias if f["tipo"] == "año"]
    return filas


def _variante(f: dict[str, Any]) -> list[str]:
    if f["misma_lectura"] is None:
        return ["", "", "", "", "Sin celdas"]
    return [
        _mm(f["efecto_valor_unitario"]), _mm(f["efecto_cantidad"]), _n(100 * f["ivu"], 1),
        _n(100 * f["cantidad"], 1), "Sí" if f["misma_lectura"] else "**No**",
    ]  # fmt: skip


def _cambios(robustez: list[dict[str, Any]]) -> list[list[Any]]:
    filas = []
    for nombre in ("Total cobre", "No cobre", "Total"):
        propias = [f for f in robustez if f["subindice"] == nombre]
        for tramo in dict.fromkeys(f["tramo"] for f in propias):
            distintas = [
                f["variante"] for f in propias
                if f["tramo"] == tramo and f["misma_lectura"] is False
                and f["variante"] not in indices.COMPLEMENTOS
            ]  # fmt: skip
            filas.append([nombre, tramo, ", ".join(distintas) or "Ninguna"])
    return filas

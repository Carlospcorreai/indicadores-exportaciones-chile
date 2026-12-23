"""Escribe docs/indices_detalle.md con las tablas de la serie de índices."""

from pathlib import Path
from typing import Any

from expochile import indices
from expochile.validacion import _mm, _n, _pct, _tabla

Tablas = dict[str, tuple[dict[str, str], list[tuple[Any, ...]]]]
PRODUCTOS = 8


def escribir(tablas: Tablas, parametros: dict[str, Any], destino: Path) -> None:
    datos = {
        nombre: [dict(zip(columnas, fila, strict=True)) for fila in filas]
        for nombre, (columnas, filas) in tablas.items()
    }
    respuesta = parametros["lectura"]["anio_respuesta"]
    inicio = parametros["ivu"]["anio_base"]
    acumulado = f"{inicio}–{respuesta}"
    principal = [f for f in datos["anual"] if f["variante"] == indices.PRINCIPAL]
    sin_atipicos = {
        (f["subindice"], f["anio"]): f for f in datos["anual"] if f["variante"] == "sin atípicos"
    }
    anios = sorted({f["anio"] for f in principal})
    nombres = list(indices.SUBINDICES)
    por_clave = {(f["subindice"], f["anio"]): f for f in principal}

    def rotulo(anio: int) -> str:
        return f"{anio} (parcial)" if por_clave["Total", anio]["parcial"] else str(anio)

    def cadena(campo: str, tabla: dict[tuple[str, int], dict[str, Any]] = por_clave) -> str:
        filas = [[inicio, *(["100,0"] * len(nombres))]]
        filas += [[rotulo(a), *(_n(tabla[n, a][campo], 1) for n in nombres)] for a in anios]
        return _tabla(["Año", *nombres], filas)

    partes_ = ["valor_unitario", "cantidad", "nuevos_discontinuados", "sin_celda_comparable",
               "no_descomponible"]  # fmt: skip
    encabezado = ["Variación", "Valor unitario", "Cantidad", "Nuevos o discontinuados",
                  "Sin celda comparable", "No descomponible"]  # fmt: skip
    dolares = []
    for nombre in ("Total cobre", "No cobre", "Total"):
        filas = [f for f in datos["descomposicion"] if f["subindice"] == nombre]
        suma = [f for f in filas if f["anio"] <= respuesta]
        campos = ["variacion", *partes_]
        cuerpo = [[rotulo(f["anio"]), *(_mm(f[c]) for c in campos)] for f in filas]
        cuerpo.append([f"**{acumulado}**", *(f"**{_mm(sum(f[c] for f in suma))}**" for c in campos)])
        dolares += [f"### {nombre}\n", _tabla(["Año", *encabezado], cuerpo)]

    robustez = [f for f in datos["robustez"] if f["tramo"] == acumulado]
    marcados = [f for f in principal if f["marcado"]]
    orden = {}
    for f in datos["productos"]:
        if f["anio"] <= respuesta:
            previo = orden.setdefault(f["categoria"], [0.0, 0.0])
            previo[0] += f["efecto_valor_unitario"]
            previo[1] += f["efecto_cantidad"]
    texto = [
        "# Detalle de los índices 2012–2026\n",
        "Generado por `make indices`. La interpretación está en "
        "[`indices_2012_2026.md`](indices_2012_2026.md). Montos en US$ MM corrientes. "
        "El último año compara solo los meses disponibles y es provisorio.\n",
        "## Índice de valor unitario encadenado\n",
        f"Fisher, {inicio} = 100.\n",
        cadena("ivu_encadenado"),
        "## Índice de valor unitario sin atípicos\n",
        "Mismo cálculo sin las celdas marcadas como atípicas. La sección 12 de la metodología "
        "pide leerlo en los años en que Laspeyres y Paasche se alejan.\n",
        cadena("ivu_encadenado", sin_atipicos),
        "## Índice de cantidad encadenado\n",
        f"Implícito en el Fisher, sobre celdas comparables, {inicio} = 100.\n",
        cadena("cantidad_encadenada"),
        "## Índice de cantidad sin atípicos\n",
        cadena("cantidad_encadenada", sin_atipicos),
        "## Eslabones de valor unitario\n",
        _tabla(["Año", *nombres],
               ([rotulo(a), *(_n(por_clave[n, a]["fisher"], 3) for n in nombres)] for a in anios)),
        "## Descomposición en dólares\n",
        *dolares,
        "## Años con Laspeyres y Paasche distantes\n",
        _tabla(
            ["Subíndice", "Año", "Laspeyres", "Paasche", "Razón", "Fisher", "Fisher sin atípicos",
             "Razón sin atípicos"],
            ([f["subindice"], f["anio"], _n(f["laspeyres"], 3), _n(f["paasche"], 3),
              _n(f["laspeyres_paasche"], 3), _n(f["fisher"], 3),
              _n(sin_atipicos[f["subindice"], f["anio"]]["fisher"], 3),
              _n(sin_atipicos[f["subindice"], f["anio"]]["laspeyres_paasche"], 3)]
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
        f"## Encadenado contra comparación directa, {acumulado}\n",
        _tabla(
            ["Subíndice", "Encadenado", "Directo", "Distancia", "Publicar ambos",
             "Laspeyres/Paasche directo", f"Cobertura {inicio}", f"Cobertura {respuesta}"],
            ([f["subindice"], _n(100 * f["ivu_encadenado"], 1), _n(100 * f["ivu_directo"], 1),
              _pct(f["distancia"]), "Sí" if f["publicar_ambos"] else "No",
              _n(f["laspeyres_paasche_directo"], 3), _pct(f["cobertura_anterior"]),
              _pct(f["cobertura_actual"])] for f in datos["directa"]),
        ),
        "## Contraste externo\n",
        "Variaciones en 12 meses. La distancia es propio menos externo, en puntos porcentuales. "
        "El Laspeyres por código no separa por país ni incluye atípicos.\n",
        _tabla(
            ["Fuente", "Subíndice", "Variante", "Períodos", "Correlación", "Distancia media absoluta",
             "Distancia media"],
            ([a, b, v, n, _n(c, 3), _n(d, 1), _n(e, 1)]
             for a, b, v, n, c, d, e in indices.resumir_contraste(tablas["contrastes"][1])),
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

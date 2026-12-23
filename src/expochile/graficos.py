"""Gráficos del informe, en SVG y en dos anchos: computador y teléfono."""

import math
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("svg")
import matplotlib.pyplot as plt
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter, MultipleLocator

Datos = dict[str, list[dict[str, Any]]]
# El color sigue a la serie en todo el informe.
COLOR = {
    "Cobre": "#f47230",
    "No cobre": "#00b894",
    "Cobre refinado": "#6a4ce2",
    "Concentrados de cobre": "#ee7fac",
    "valor_unitario": "#257de0",
    "cantidad": "#f2a600",
    "resto": "#a3a3a3",
    # Los mismos del tablero.
    "fob": "#6b6b6b",
    "deflactado": "#b87700",
}
TINTA, TINTA_SUAVE, GRILLA = "#191919", "#666666", "#e4e4e4"
FUENTE = "system-ui, -apple-system, 'Segoe UI', Arial, sans-serif"
ESTILO = {
    "svg.fonttype": "none",
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "text.color": TINTA,
    "axes.edgecolor": GRILLA,
    "axes.labelcolor": TINTA_SUAVE,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.spines.left": False,
    "axes.grid": True,
    "axes.grid.axis": "y",
    "axes.axisbelow": True,
    "axes.titlesize": 10.5,
    "axes.titleweight": "bold",
    "axes.titlelocation": "left",
    "grid.color": GRILLA,
    "grid.linewidth": 0.8,
    "xtick.color": TINTA_SUAVE,
    "ytick.color": TINTA_SUAVE,
    "xtick.major.size": 0,
    "ytick.major.size": 0,
    "xtick.major.pad": 7,
    "ytick.major.pad": 6,
    "legend.frameon": False,
    "lines.linewidth": 2,
    "lines.solid_capstyle": "round",
}


def miles(valor: float, _: Any = None) -> str:
    return f"{round(valor) + 0.0:,.0f}".replace(",", ".").replace("-", "−")


def _paneles(ancho: bool, alto: float) -> tuple[Figure, list[Axes]]:
    """Dos paneles: lado a lado en computador, uno sobre otro en teléfono."""
    if ancho:
        figura, ejes = plt.subplots(1, 2, figsize=(7.6, alto), sharey=True)
    else:
        figura, ejes = plt.subplots(2, 1, figsize=(4, 1.75 * alto), sharey=True)
    return figura, list(ejes)


def _linea(eje: Axes, puntos: list[tuple[int, float]], color: str, parcial: bool) -> None:
    """Línea con punto final; el último año parcial va con punto hueco."""
    x, y = zip(*puntos, strict=True)
    eje.plot(x, y, color=color)
    relleno = "white" if parcial else color
    eje.plot(x[-1:], y[-1:], "o", ms=7, mfc=relleno, mec=color, mew=2, clip_on=False)


def _rotulo(eje: Axes, x: float, y: float, texto: str, dy: float = 0) -> None:
    eje.annotate(texto, (x, y), (8, dy), textcoords="offset points", va="center", fontsize=9.5)


def _anios(eje: Axes, ultimo: int, paso: int = 4) -> None:
    eje.set_xticks(range(2012, ultimo + 1, paso))


def exportaciones(datos: Datos, ancho: bool) -> Figure:
    """Dólares FOB y valor deflactado. El último año va suelto porque tiene menos meses."""
    figura, ejes = _paneles(ancho, 3.6)
    fob = ("FOB", "principal", "fob_usd", "fob", "-")
    deflactado = ("Deflactado", "principal", "fob_deflactado_usd", "deflactado", "-")
    todos = ("Deflactado,\ncon atípicos", "con todos los registros", "fob_deflactado_usd",
             "deflactado", (0, (2, 1.5)))  # fmt: skip
    paneles = [("Cobre", "Total cobre", [fob, deflactado]),
               ("No cobre", "No cobre", [todos, fob, deflactado])]  # fmt: skip
    for eje, (titulo, grupo, series) in zip(ejes, paneles, strict=True):
        for nombre, variante, campo, color, trazo in series:
            puntos = [(f["anio"], f[campo] / 1e9) for f in datos["valor_deflactado"]
                      if (f["nivel"], f["nombre"], f["variante"]) == ("grupo", grupo, variante)]
            *completos, (anio, valor) = puntos
            x, y = zip(*completos, strict=True)
            grosor = 2 if trazo == "-" else 1.4
            eje.plot(x, y, color=COLOR[color], ls=trazo, lw=grosor)
            eje.plot([anio], [valor], "o", ms=6, mfc="white", mec=COLOR[color], mew=grosor)
            _rotulo(eje, anio, valor, nombre)
        eje.set_title(titulo)
        eje.set_xlim(2011.4, 2026 + 5.6)
        _anios(eje, 2026, 7)
        eje.yaxis.set_major_locator(MultipleLocator(20))
        eje.tick_params(labelleft=True)
    # Al final: los dos paneles comparten el eje y deben caber todos los puntos.
    ejes[0].set_ylim(0, 20 * math.ceil(max(eje.dataLim.ymax for eje in ejes) / 20))
    return figura


def descomposicion(datos: Datos, ancho: bool) -> Figure:
    figura, ejes = _paneles(ancho, 3.7)
    partes = [("valor_unitario", "Valor unitario"), ("cantidad", "Cantidad"), ("resto", "Resto")]
    for eje, (titulo, subindice) in zip(
        ejes, [("Cobre", "Total cobre"), ("No cobre", "No cobre")], strict=True
    ):
        filas = [f for f in datos["descomposicion"]
                 if f["subindice"] == subindice and f["variante"] == "principal"]  # fmt: skip
        for f in filas:
            f = f | {"resto": f["variacion"] - f["valor_unitario"] - f["cantidad"]}
            alto = {True: 0.0, False: 0.0}
            for parte, _ in partes:
                valor = f[parte] / 1e9
                eje.bar(f["anio"], valor, 0.72, bottom=alto[valor > 0], color=COLOR[parte],
                        edgecolor="white", linewidth=1)  # fmt: skip
                alto[valor > 0] += valor
        eje.plot([f["anio"] for f in filas], [f["variacion"] / 1e9 for f in filas], "D",
                 ms=4.5, color=TINTA, mec="white", mew=1)  # fmt: skip
        eje.axhline(0, color=TINTA_SUAVE, lw=0.9)
        eje.set_title(titulo)
        eje.set_xticks(range(2014, 2027, 4))
        eje.yaxis.set_major_formatter(FuncFormatter(miles))
        eje.yaxis.set_major_locator(MultipleLocator(5))
        eje.tick_params(labelleft=True)
    marcas = [plt.Rectangle((0, 0), 1, 1, color=COLOR[p]) for p, _ in partes]
    marcas.append(plt.Line2D([], [], ls="", marker="D", ms=5, color=TINTA))
    figura.legend(marcas, [*(n for _, n in partes), "Variación total"], loc="upper left",
                  ncols=4 if ancho else 2, bbox_to_anchor=(0, 1.06 if ancho else 1.08),
                  handlelength=1, handleheight=1, columnspacing=1.4)  # fmt: skip
    return figura


def _indices(
    datos: Datos, ancho: bool, series: list[tuple[str, str, str, str]]
) -> Figure:
    """Índice de valor unitario y de cantidad; series = subíndice, variante, color, nombre."""
    figura, ejes = _paneles(ancho, 3.6)
    campos = [("ivu_encadenado", "Valor unitario"), ("cantidad_encadenada", "Cantidad")]
    for eje, (campo, titulo) in zip(ejes, campos, strict=True):
        finales = []
        for subindice, variante, color, nombre in series:
            filas = [f for f in datos["indices"]
                     if f["subindice"] == subindice and f["variante"] == variante]  # fmt: skip
            puntos = [(2012, 100.0), *((f["anio"], f[campo]) for f in filas)]
            _linea(eje, puntos, color, filas[-1]["parcial"])
            finales.append((puntos[-1][1], nombre))
        # Dos rótulos cercanos se separan lo justo para no encimarse.
        bajo, alto = sorted(finales)
        cerca = max(0.0, 14 - 0.8 * (alto[0] - bajo[0])) / 2
        for (valor, nombre), dy in ((bajo, -cerca), (alto, cerca)):
            _rotulo(eje, 2026, valor, f"{nombre} {miles(valor)}", dy)
        eje.axhline(100, color=TINTA_SUAVE, lw=0.9)
        eje.set_title(titulo)
        eje.set_xlim(2011.4, 2026 + 8)
        _anios(eje, 2026, 7)
        eje.tick_params(labelleft=True)
    # Al final: los dos paneles comparten el eje y deben caber todos los puntos.
    ejes[0].set_ylim(0, 1.05 * max(eje.dataLim.ymax for eje in ejes))
    return figura


def cobre(datos: Datos, ancho: bool) -> Figure:
    return _indices(datos, ancho, [
        ("Cobre refinado", "principal", COLOR["Cobre refinado"], "Refinado"),
        ("Concentrados de cobre", "principal", COLOR["Concentrados de cobre"], "Concentrados"),
    ])  # fmt: skip


def no_cobre(datos: Datos, ancho: bool) -> Figure:
    return _indices(datos, ancho, [
        ("No cobre", "con todos los registros", COLOR["resto"], "Con atípicos"),
        ("No cobre", "principal", COLOR["No cobre"], "Sin atípicos"),
    ])  # fmt: skip


def productos(datos: Datos, ancho: bool) -> Figure:
    filas = datos["categorias_acumuladas"]
    if ancho:
        figura, ejes = plt.subplots(1, 2, figsize=(7.6, 3.9), sharey=True, sharex=True)
    else:
        figura, ejes = plt.subplots(2, 1, figsize=(4, 7), sharex=True)
    nombres = [
        re.sub(r"^Minerales de (\w+) y sus concentrados$", lambda m: m[1].capitalize(), f["categoria"])
        for f in filas
    ]
    # Espacio a cada lado para que las cifras no toquen los nombres.
    extremos = [f[c] / 1e6 for f in filas for c in ("cantidad", "valor_unitario")]
    holgura = (0.2 if ancho else 0.24) * (max(extremos) - min(extremos))
    for eje, (campo, titulo) in zip(
        ejes, [("cantidad", "Cantidad"), ("valor_unitario", "Valor unitario")], strict=True
    ):
        valores = [f[campo] / 1e6 for f in filas]
        eje.barh(nombres, valores, 0.62, color=COLOR[campo])
        for i, valor in enumerate(valores):
            eje.annotate(miles(valor), (valor, i), (4 if valor >= 0 else -4, 0),
                         textcoords="offset points", va="center",
                         ha="left" if valor >= 0 else "right", fontsize=9)  # fmt: skip
        eje.axvline(0, color=TINTA_SUAVE, lw=0.9)
        eje.grid(False)
        eje.set_xticks([])
        eje.spines["bottom"].set_visible(False)
        eje.set_title(titulo)
        eje.tick_params(axis="y", colors=TINTA, labelleft=eje is ejes[0] or not ancho)
        eje.set_xlim(min(0, *extremos) - holgura, max(0, *extremos) + holgura)
    ejes[0].invert_yaxis()
    if not ancho:
        ejes[1].invert_yaxis()
    return figura


GRAFICOS: dict[str, Callable[[Datos, bool], Figure]] = {
    "exportaciones": exportaciones,
    "descomposicion": descomposicion,
    "cobre": cobre,
    "no_cobre": no_cobre,
    "productos": productos,
}


def dibujar(datos: Datos, destino: Path) -> list[Path]:
    """Escribe cada gráfico en ambos anchos. El mismo dato da el mismo archivo."""
    destino.mkdir(parents=True, exist_ok=True)
    rutas = []
    with plt.rc_context(ESTILO):
        for nombre, funcion in GRAFICOS.items():
            for ancho in (True, False):
                # Identificadores fijos y distintos en cada archivo: el informe los incrusta juntos.
                plt.rcParams["svg.hashsalt"] = f"{nombre}{ancho}"
                figura = funcion(datos, ancho)
                figura.tight_layout(w_pad=2, h_pad=2)
                ruta = destino / f"{nombre}{'' if ancho else '_angosto'}.svg"
                figura.savefig(ruta, metadata={"Date": None}, bbox_inches="tight", pad_inches=0.05)
                plt.close(figura)
                texto = ruta.read_text(encoding="utf-8").replace("'DejaVu Sans'", FUENTE)
                ruta.write_text(texto, encoding="utf-8")
                rutas.append(ruta)
    return rutas

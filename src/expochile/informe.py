"""Prepara el informe: tablas publicables, cifras del texto, cuadros y gráficos.

Quarto solo compone la página. Todos los números propios salen de aquí.
"""

import hashlib
import math
import re
import statistics
from pathlib import Path
from typing import Any

import duckdb

from expochile import cobre as cobre_mes
from expochile import concentrados as contraste
from expochile import descarga, graficos, tablero
from expochile.indices import (
    BENNET,
    COMPLEMENTOS,
    DIRECTA,
    PRECIO_COBRE,
    PRINCIPAL,
    SIN_CELDAS,
    TODOS,
)
from expochile.ivu import Celda, fisher

SUMAS = "SHA256SUMS"
PRODUCTOS = 9
# Exportación del año de la respuesta desde la que un producto entra al cuadro, en US$.
VALOR_PRINCIPAL = 1e9
Datos = graficos.Datos
MESES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
    "octubre", "noviembre", "diciembre",
]  # fmt: skip

# Tablas agregadas que acompañan al informe. Se redondean para que los decimales
# finales no dependan del equipo.
CONSULTAS = {
    "exportaciones": """
        SELECT anio, meses,
            CASE WHEN grupo IN ('Total', 'No cobre') THEN grupo ELSE 'Cobre' END AS grupo,
            round(sum(fob_usd), 2) AS fob_usd,
            round(sum(fob_mismos_meses_anio_anterior_usd), 2) AS fob_mismos_meses_anio_anterior_usd
        FROM resumen_anual GROUP BY ALL ORDER BY ALL
    """,
    "descomposicion": """
        SELECT variante, subindice, anio, round(COLUMNS([
            'fob_anterior', 'fob_actual', 'variacion', 'valor_unitario', 'cantidad',
            'nuevos_discontinuados', 'sin_celda_comparable', 'registros_atipicos',
            'no_descomponible']), 2),
            round(cobertura_anterior, 6) AS cobertura_anterior,
            round(cobertura_actual, 6) AS cobertura_actual
        FROM descomposicion ORDER BY ALL
    """,
    "indices": """
        SELECT variante, subindice, anio, parcial, marcado, round(COLUMNS([
            'laspeyres', 'paasche', 'fisher', 'tornqvist', 'montgomery_vartia',
            'indice_cantidad', 'ivu_encadenado', 'cantidad_encadenada']), 6)
        FROM anual
        WHERE variante IN ('principal', 'con todos los registros', 'sin celdas atípicas')
        ORDER BY ALL
    """,
    "variantes": """
        SELECT subindice, tramo, variante,
            round(efecto_valor_unitario, 2) AS efecto_valor_unitario,
            round(efecto_cantidad, 2) AS efecto_cantidad, round(ivu, 6) AS ivu,
            round(cantidad, 6) AS cantidad, misma_lectura
        FROM robustez ORDER BY ALL
    """,
    "influencia": """
        SELECT subindice, tipo, excluido,
            round(efecto_valor_unitario, 2) AS efecto_valor_unitario,
            round(efecto_cantidad, 2) AS efecto_cantidad, round(ivu, 6) AS ivu,
            round(cantidad, 6) AS cantidad, misma_lectura
        FROM influencia ORDER BY ALL
    """,
    "directa": """
        SELECT variante, subindice, publicar_ambos, round(COLUMNS([
            'ivu_encadenado', 'ivu_directo', 'distancia', 'laspeyres_paasche_directo',
            'cobertura_anterior', 'cobertura_actual']), 6)
        FROM directa ORDER BY ALL
    """,
    "categorias": """
        SELECT anio, CASE WHEN grupo = 'No cobre' THEN grupo ELSE 'Cobre' END AS grupo, categoria,
            round(sum(efecto_valor_unitario), 2) AS valor_unitario,
            round(sum(efecto_cantidad), 2) AS cantidad
        FROM productos GROUP BY ALL ORDER BY ALL
    """,
    "contrastes": """
        SELECT fuente, subindice, variante, count(*) AS periodos,
            round(corr(propio, externo), 6) AS correlacion,
            round(100 * avg(abs(propio - externo)), 6) AS distancia_media_absoluta
        FROM contrastes GROUP BY ALL ORDER BY ALL
    """,
    "provisorios": """
        SELECT anio, semestre, grupo, round(fob_usd, 2) AS fob_usd,
            round(fob_provisorio_usd, 2) AS fob_provisorio_usd
        FROM provisorios ORDER BY ALL
    """,
    "registros_atipicos": """
        SELECT anio, grupo, resultado, lado, dato_alternativo, registros,
            round(fob_usd, 2) AS fob_usd
        FROM registros_atipicos ORDER BY ALL
    """,
    "atipicos_codigos": """
        SELECT codigo, categoria, registros, registros_atipicos, round(fob_usd, 2) AS fob_usd,
            round(fob_atipico_usd, 2) AS fob_atipico_usd
        FROM atipicos_codigos ORDER BY ALL
    """,
    "atipicos_deteccion": """
        SELECT grupo, factor, round(COLUMNS([
            'valor_si_se_multiplica', 'valor_si_se_divide', 'registros_si_se_multiplica',
            'registros_si_se_divide']), 6)
        FROM atipicos_deteccion ORDER BY ALL
    """,
    "tablero_fob": """
        SELECT anio, meses, sector, producto, round(COLUMNS([
            'fob_usd', 'fob_mismos_meses_anio_anterior_usd']), 2)
        FROM tablero_fob ORDER BY ALL
    """,
    "tablero_sumas": """
        SELECT anio, producto, variante, round(COLUMNS([
            'fob_anterior', 'fob_actual', 'suma_laspeyres', 'suma_paasche']), 2)
        FROM tablero_sumas ORDER BY ALL
    """,
    # Valor FOB de cada grupo y producto, y el mismo valor dividido por su índice de Fisher
    # encadenado. Las sumas del Fisher se agregan entre productos, igual que en el tablero.
    # El índice se corta en el primer año sin celdas comparables.
    "valor_deflactado": """
        WITH partes AS (
            SELECT f.*, v.variante, s.* EXCLUDE (anio, producto, variante),
                f.producto IN (SELECT producto FROM tablero_sumas) AS con_indice,
                unnest([
                    {'nivel': 'grupo', 'nombre': 'Total'},
                    {'nivel': 'grupo',
                     'nombre': if(f.sector = 'Cobre', 'Total cobre', 'No cobre')},
                    {'nivel': 'producto', 'nombre': f.producto}
                ], recursive := true)
            FROM (FROM tablero_fob) f
            CROSS JOIN (SELECT DISTINCT variante FROM tablero_sumas) v
            LEFT JOIN (FROM tablero_sumas) s
                ON (s.anio, s.producto, s.variante) = (f.anio, f.producto, v.variante)
        ), por_anio AS (
            SELECT variante, nivel, nombre, anio, any_value(meses) AS meses,
                bool_or(con_indice) AS con_indice, sum(fob_usd) AS fob,
                sum(fob_mismos_meses_anio_anterior_usd) AS previo,
                sum(suma_laspeyres) / nullif(sum(fob_anterior), 0) AS laspeyres,
                sum(fob_actual) / nullif(sum(suma_paasche), 0) AS paasche,
                least(
                    sum(fob_anterior)
                        / sum(fob_mismos_meses_anio_anterior_usd) FILTER (con_indice),
                    sum(fob_actual) / sum(fob_usd) FILTER (con_indice)
                ) AS cobertura
            FROM partes GROUP BY ALL
        ), encadenado AS (
            SELECT *, sqrt(laspeyres * paasche) AS fisher,
                if(con_indice AND count(laspeyres) OVER w = anio - min(anio) OVER (),
                    round(100 * coalesce(product(sqrt(laspeyres * paasche)) OVER w, 1), 6),
                    NULL) AS ivu
            FROM por_anio WINDOW w AS (PARTITION BY variante, nivel, nombre ORDER BY anio)
        )
        SELECT variante, nivel, nombre, anio, meses, round(fob, 2) AS fob_usd, ivu,
            round(100 * round(fob, 2) / ivu, 2) AS fob_deflactado_usd,
            round(fob / nullif(previo, 0) - 1, 6) AS variacion_fob,
            round(if(ivu IS NULL, NULL, fob / nullif(previo, 0) / fisher - 1), 6)
                AS variacion_deflactada,
            round(cobertura, 6) AS cobertura,
            round(laspeyres / paasche, 6) AS laspeyres_paasche
        FROM encadenado ORDER BY ALL
    """,
    "cobre_mensual": """
        SELECT anio, mes, producto, causa, registros_atipicos,
            round(COLUMNS(['fob_usd', 'fob_atipico_usd']), 2),
            round(COLUMNS([
            'peso_neto_t', 'peso_bruto_t', 'peso_neto_atipico_t', 'valor_unitario',
            'precio_internacional', 'registro_valor_unitario', 'registro_peso_neto_t']), 3),
            round(COLUMNS(['diferencia', 'diferencia_con_todos', 'ajuste', 'parte_sin_ajuste',
            'cambio_precio_anterior', 'cambio_precio_posterior', 'diferencia_sin_registro']), 6)
        FROM cobre_mensual ORDER BY producto, anio, mes
    """,
    "comparables": """
        SELECT comparable, fuente, medida, anio, round(valor, 6) AS valor
        FROM comparables ORDER BY ALL
    """,
}
ORIGEN = {
    "serie": ["resumen_anual", "provisorios", "tablero_fob", "registros_atipicos",
              "atipicos_codigos", "atipicos_deteccion"],  # fmt: skip
    "indices": ["anual", "descomposicion", "robustez", "influencia", "directa", "productos",
                "contrastes", "tablero_sumas", "comparables", "cobre_mensual"],  # fmt: skip
}


class ErrorInforme(RuntimeError):
    """Falta una tabla o el texto del informe ya no corresponde a los datos."""


def mm(valor: float) -> str:
    """Dólares a millones, con separador de miles."""
    return graficos.miles(valor / 1e6)


def numero(valor: float, decimales: int = 1) -> str:
    # Sumar cero evita que un valor mínimo negativo se escriba "−0".
    texto = f"{round(valor, decimales) + 0.0:,.{decimales}f}"
    return texto.translate(str.maketrans({",": ".", ".": ",", "-": "−"}))


def pct(valor: float, decimales: int = 0) -> str:
    return f"{numero(100 * valor, decimales)}%"


def enumerar(partes: list[str]) -> str:
    """Lista en prosa: "a, b y c"."""
    return " y ".join([", ".join(partes[:-1]), partes[-1]] if len(partes) > 1 else partes)


def cuadro(encabezado: list[str], filas: list[list[str]]) -> str:
    """Tabla Markdown: la primera columna a la izquierda y las demás a la derecha."""
    lineas = [encabezado, [":--", *["--:"] * (len(encabezado) - 1)], *filas]
    return "\n".join("| " + " | ".join(linea) + " |" for linea in lineas) + "\n"


def publicar_datos(indicadores: Path, destino: Path) -> tuple[Datos, list[str]]:
    """Escribe las tablas agregadas y devuelve sus filas y cuáles cambiaron."""
    previas = {}
    if (destino / SUMAS).exists():
        for linea in (destino / SUMAS).read_text(encoding="utf-8").splitlines():
            suma, nombre = linea.split("  ")
            previas[nombre] = suma
    destino.mkdir(parents=True, exist_ok=True)
    datos: Datos = {}
    sumas = {}
    with duckdb.connect(config={"threads": 1}) as con:
        for carpeta, tablas in ORIGEN.items():
            for tabla in tablas:
                ruta = indicadores / carpeta / f"{tabla}.parquet"
                if not ruta.exists():
                    raise ErrorInforme(f"Falta {ruta.name}: ejecuta make serie y make indices")
                con.read_parquet(str(ruta)).create_view(f"origen_{tabla}")
        for nombre, consulta in CONSULTAS.items():
            for tabla in sum(ORIGEN.values(), []):
                consulta = consulta.replace(f"FROM {tabla}", f"FROM origen_{tabla}")
            resultado = con.execute(consulta)
            columnas = [c[0] for c in resultado.description or []]
            datos[nombre] = [dict(zip(columnas, f, strict=True)) for f in resultado.fetchall()]
            ruta = destino / f"{nombre}.csv"
            con.sql(consulta).write_csv(str(ruta))
            sumas[ruta.name] = hashlib.sha256(ruta.read_bytes()).hexdigest()
    texto = "".join(f"{suma}  {nombre}\n" for nombre, suma in sorted(sumas.items()))
    (destino / SUMAS).write_text(texto, encoding="utf-8")
    cambios = sorted(n for n in sumas | previas if previas.get(n) != sumas.get(n))
    return datos, cambios


class Lector:
    """Consultas sobre las tablas publicadas, para el texto y los cuadros."""

    def __init__(self, datos: Datos, parametros: dict[str, Any]) -> None:
        self.datos = datos
        self.inicio = parametros["ivu"]["anio_base"]
        self.respuesta = parametros["lectura"]["anio_respuesta"]
        self.final = parametros["periodo"]["anio_final"]
        self.tramo = f"{self.inicio}–{self.respuesta}"
        self.tramo_final = f"{self.final - 1}–{self.final}"
        self.reglas = parametros["precio_cobre"]
        self.cobertura_min = parametros["ivu"]["criterios"]["cobertura_minima"]
        self.limites = tuple(
            parametros["lectura"][f"laspeyres_paasche_{x}"] for x in ("min", "max")
        )

    def partes(self, subindice: str, desde: int, hasta: int) -> dict[str, float]:
        filas = [f for f in self.datos["descomposicion"]
                 if f["subindice"] == subindice and desde <= f["anio"] <= hasta
                 and f["variante"] == PRINCIPAL]  # fmt: skip
        campos = ["variacion", "valor_unitario", "cantidad", "nuevos_discontinuados",
                  "sin_celda_comparable", "registros_atipicos", "no_descomponible"]  # fmt: skip
        return {c: sum(f[c] for f in filas) for c in campos}

    def inicios(self, subindice: str) -> dict[int, dict[str, float]]:
        """Descomposición hasta el año de la respuesta desde cada año de inicio posible."""
        return {a: self.partes(subindice, a + 1, self.respuesta)
                for a in range(self.inicio, self.respuesta)}  # fmt: skip

    def domina(self, subindice: str) -> dict[int, str]:
        """Efecto mayor, en valor absoluto, desde cada año de inicio."""
        return {a: max(("valor_unitario", "cantidad"), key=lambda e: abs(p[e]))
                for a, p in self.inicios(subindice).items()}  # fmt: skip

    def indice(self, subindice: str, anio: int, variante: str = PRINCIPAL) -> dict[str, Any]:
        return next(f for f in self.datos["indices"] if f["subindice"] == subindice
                    and f["anio"] == anio and f["variante"] == variante)  # fmt: skip

    def variantes(self, subindice: str, tramo: str) -> list[dict[str, Any]]:
        """Las que cuentan para decidir si una conclusión es robusta."""
        return [f for f in self.datos["variantes"] if f["subindice"] == subindice
                and f["tramo"] == tramo and f["variante"] not in COMPLEMENTOS
                and f["misma_lectura"] is not None]  # fmt: skip

    def variante(self, subindice: str, nombre: str) -> dict[str, Any]:
        return next(f for f in self.variantes(subindice, self.tramo) if f["variante"] == nombre)

    def sin_producto(self, subindice: str, producto: str) -> dict[str, Any]:
        return next(f for f in self.datos["influencia"]
                    if (f["subindice"], f["tipo"], f["excluido"])
                    == (subindice, "producto", producto))  # fmt: skip

    def cambian(self, subindice: str, tramo: str) -> list[str]:
        """Variantes que cambian el signo de un efecto o cuál es mayor."""
        return [f["variante"] for f in self.variantes(subindice, tramo) if not f["misma_lectura"]]

    def marcados(self, subindice: str, variante: str) -> list[int]:
        """Años en que Laspeyres y Paasche se alejan más de lo aceptado."""
        return [f["anio"] for f in self.datos["indices"] if f["marcado"]
                and (f["subindice"], f["variante"]) == (subindice, variante)]  # fmt: skip

    def contraste(self, fuente: str, subindice: str, variante: str) -> dict[str, Any]:
        return next(f for f in self.datos["contrastes"]
                    if (f["fuente"], f["subindice"], f["variante"])
                    == (fuente, subindice, variante))  # fmt: skip

    def atipico(self, no_cobre: bool | None = None) -> tuple[int, float]:
        """Registros atípicos y su parte del valor evaluado, en toda la serie."""
        filas = [f for f in self.datos["registros_atipicos"]
                 if no_cobre in (None, f["grupo"] == "No cobre")
                 and f["resultado"] != "no evaluable"]  # fmt: skip
        fuera = [f for f in filas
                 if f["resultado"] not in ("dentro de los límites", "menos registros que el mínimo")]
        fob = math.fsum(f["fob_usd"] for f in fuera) / math.fsum(f["fob_usd"] for f in filas)
        return sum(f["registros"] for f in fuera), fob

    def rango(self, subindice: str, campo: str, tramo: str) -> tuple[float, float]:
        valores = [f[campo] for f in self.variantes(subindice, tramo)]
        return min(valores), max(valores)

    def exportado(self, grupo: str, anio: int) -> dict[str, Any]:
        return next(f for f in self.datos["exportaciones"]
                    if f["grupo"] == grupo and f["anio"] == anio)  # fmt: skip

    def provisorio(self, anio: int, semestre: int) -> float:
        f = next(f for f in self.datos["provisorios"]
                 if (f["anio"], f["semestre"], f["grupo"]) == (anio, semestre, "Cobre"))  # fmt: skip
        return f["fob_provisorio_usd"] / f["fob_usd"]

    def concentrados(self, desde: int, hasta: int) -> tuple[float, float]:
        """Precio de los concentrados entre dos años: este índice y el del Banco Central."""
        nombre = "Concentrados de cobre"
        propio = [self.indice(nombre, a)["ivu_encadenado"] for a in (desde, hasta)]
        central = {
            f["anio"]: f["valor"] for f in self.datos["comparables"]
            if (f["comparable"], f["fuente"], f["medida"]) == (nombre, "Banco Central", "precio")
        }  # fmt: skip
        return propio[1] / propio[0], central[hasta] / central[desde]

    def cobre(self, producto: str) -> list[dict[str, Any]]:
        """Meses de un producto de cobre, de mayor a menor diferencia con el precio."""
        filas = [f for f in self.datos["cobre_mensual"] if f["producto"] == producto]
        return sorted(filas, key=lambda f: -abs(f["diferencia"]))

    def cobre_mes(self, producto: str, anio: int, mes: int) -> dict[str, Any]:
        return next(f for f in self.cobre(producto) if (f["anio"], f["mes"]) == (anio, mes))

    def correlacion_precio(self, producto: str, mes: int, provisorio: bool = False) -> float:
        """Correlación entre la diferencia del mes y el cambio del precio hasta otro mes.

        mes: -1 para el anterior, 3 para el tercero después del embarque. Los registros
        anómalos se excluyen de la diferencia.
        """
        filas = self.cobre(producto)
        precios = {f["anio"] * 12 + f["mes"]: f["precio_internacional"] for f in filas}
        minimo = self.reglas["parte_sin_ajuste_min"]
        diferencias, cambios = [], []
        for f in filas:
            otro = precios.get(f["anio"] * 12 + f["mes"] + mes)
            if otro is not None and (f["parte_sin_ajuste"] >= minimo) == provisorio:
                anomalo = f["causa"] == cobre_mes.REGISTRO
                diferencias.append(f["diferencia_sin_registro" if anomalo else "diferencia"])
                cambios.append(otro / f["precio_internacional"] - 1)
        return statistics.correlation(diferencias, cambios)

    def mejor_plazo(self, producto: str) -> int:
        """Mes, después del embarque, cuyo precio acompaña mejor a la diferencia."""
        return max(range(1, 7), key=lambda m: self.correlacion_precio(producto, m))

    def ivu_refinado(self, anio: int) -> float:
        """Fisher anual del refinado con las celdas mensuales publicadas."""
        meses = {
            (f["anio"], f["mes"]): (f["fob_usd"], f["peso_neto_t"])
            for f in self.cobre("Cobre refinado")
        }
        pares = [(meses[anio - 1, m], meses[anio, m]) for m in range(1, 13)]
        return fisher(Celda(v0, v1, q0, q1) for (v0, q0), (v1, q1) in pares).fisher

    def acumulado(self, subindice: str, campo: str) -> float:
        """Índice encadenado hasta el año de la respuesta con otra fórmula."""
        return 100 * math.prod(
            self.indice(subindice, a)[campo] for a in range(self.inicio + 1, self.respuesta + 1)
        )

    def ivu_por_calculo(self, subindice: str) -> list[float]:
        """Índice del año de la respuesta según la fórmula, el camino y las celdas atípicas."""
        directa = next(f for f in self.datos["directa"]
                       if (f["variante"], f["subindice"]) == (PRINCIPAL, subindice))  # fmt: skip
        return [
            *(self.acumulado(subindice, f) for f in ("fisher", "tornqvist", "montgomery_vartia")),
            100 * directa["ivu_directo"],
            self.indice(subindice, self.respuesta, SIN_CELDAS)["ivu_encadenado"],
        ]

    def deflactado(self, nombre: str, anio: int, variante: str = PRINCIPAL) -> dict[str, Any]:
        """Dólares FOB, índice y valor deflactado de un grupo o producto."""
        return next(f for f in self.datos["valor_deflactado"]
                    if (f["nombre"], f["anio"], f["variante"]) == (nombre, anio, variante))  # fmt: skip

    def cambio(self, nombre: str, variante: str = PRINCIPAL) -> tuple[float, float]:
        """Cambio entre el inicio y el año de la respuesta: en dólares FOB y deflactado."""
        antes, ahora = (self.deflactado(nombre, a, variante) for a in (self.inicio, self.respuesta))
        fob, real = (ahora[c] / antes[c] - 1 for c in ("fob_usd", "fob_deflactado_usd"))
        return fob, real

    def rango_deflactado(self, subindice: str, otros: bool = False) -> tuple[float, float]:
        """Menor y mayor cambio deflactado con los índices de ivu_por_calculo.

        otros: deja fuera el primero, que es el cálculo principal.
        """
        fob, _ = self.cambio(subindice)
        indices = self.ivu_por_calculo(subindice)[1 if otros else 0 :]
        cambios = [(1 + fob) / (ivu / 100) - 1 for ivu in indices]
        return min(cambios), max(cambios)

    def avisos(self, producto: str) -> int:
        """Años con poca cobertura o con Laspeyres y Paasche alejados, como en el tablero."""
        anios = range(self.inicio + 1, self.respuesta + 1)
        minimo, maximo = self.limites
        buenos = 0
        for f in (self.deflactado(producto, a) for a in anios):
            buenos += (f["ivu"] is not None and f["cobertura"] >= self.cobertura_min
                       and minimo <= f["laspeyres_paasche"] <= maximo)  # fmt: skip
        return len(anios) - buenos

    def principales(self) -> list[str]:
        """Productos con índice y más de VALOR_PRINCIPAL exportado, sin las categorías "Resto"."""
        filas = [f for f in self.datos["valor_deflactado"]
                 if (f["nivel"], f["variante"], f["anio"]) == ("producto", PRINCIPAL, self.respuesta)
                 and f["ivu"] is not None and f["fob_usd"] >= VALOR_PRINCIPAL
                 and not f["nombre"].startswith("Resto")]  # fmt: skip
        return [f["nombre"] for f in sorted(filas, key=lambda f: -f["fob_usd"])]

    def concentrado_por_tonelada(self, anio: int, peso: str) -> float:
        filas = [f for f in self.cobre("Concentrados de cobre") if f["anio"] == anio]
        return math.fsum(f["fob_usd"] for f in filas) / math.fsum(f[peso] for f in filas)

    def contraste_concentrados(self, anio: int) -> dict[str, Any]:
        """Peso, cobre fino e índices de make concentrados."""
        return next(f for f in self.datos["contraste_concentrados"] if f["anio"] == anio)

    def cobre_fino(self) -> dict[int, float]:
        """Cobre fino exportado en concentrados, según Cochilco, con el año inicial = 1."""
        fino = {f["anio"]: f["cobre_fino_kt"] for f in self.datos["contraste_cochilco"]}
        return {a: fino[a] / fino[self.inicio] for a in range(self.inicio, self.respuesta + 1)}

    def banco_sobre_fino(self) -> dict[str, tuple[float, float]]:
        """Concentrados que publica el Banco Central sobre el cobre fino de Cochilco.

        Mínimo y máximo de los años anteriores a la separación y de los siguientes.
        """
        fino = {f["anio"]: 1000 * f["cobre_fino_kt"] for f in self.datos["contraste_cochilco"]}
        tramos: dict[str, list[float]] = {"antes": [], "despues": []}
        for f in self.datos["contraste_banco_central"]:
            tramo = "antes" if f["anio"] < contraste.SEPARACION else "despues"
            tramos[tramo].append(f["cantidad_t"] / fino[f["anio"]])
        return {tramo: (min(partes), max(partes)) for tramo, partes in tramos.items()}

    def cantidad_equivalente(self) -> dict[int, float]:
        """Cantidad de concentrados valorada con el precio internacional, año inicial = 1."""
        tramos = {f["tramo"]: f["cantidad"] for f in self.datos["variantes"]
                  if (f["subindice"], f["variante"])
                  == ("Concentrados de cobre", PRECIO_COBRE)}  # fmt: skip
        serie = {self.inicio: 1.0}
        for anio in range(self.inicio + 1, self.respuesta + 1):
            serie[anio] = serie[anio - 1] * tramos[f"{anio - 1}–{anio}"]
        return serie

    def parte_distancia(self, parte: str) -> tuple[float, float]:
        """Parte de la distancia de los concentrados con el Banco Central, mínima y máxima."""
        partes = [f[parte] / f["distancia"] for f in self.datos["contraste_reparto"]
                  if f["hasta"] == self.respuesta]  # fmt: skip
        return min(partes), max(partes)

    def precio_cobre(self, anio: int) -> float:
        return statistics.fmean(
            f["precio_internacional"] for f in self.cobre("Cobre refinado") if f["anio"] == anio
        )

    def categorias(self) -> list[dict[str, Any]]:
        """Categorías no cobre con mayor efecto, sumadas en el tramo de la respuesta."""
        sumas: dict[str, dict[str, Any]] = {}
        for f in self.datos["categorias"]:
            if f["grupo"] == "No cobre" and f["anio"] <= self.respuesta:
                s = sumas.setdefault(
                    f["categoria"],
                    {"categoria": f["categoria"], "valor_unitario": 0.0, "cantidad": 0.0},
                )
                s["valor_unitario"] += f["valor_unitario"]
                s["cantidad"] += f["cantidad"]
        orden = sorted(sumas.values(), key=lambda s: -abs(s["valor_unitario"]) - abs(s["cantidad"]))
        return [s for s in orden if not s["categoria"].startswith("Resto")][:PRODUCTOS]


def revisar_contraste(x: Lector) -> None:
    """El informe cita las tablas de make concentrados: deben partir de estos mismos índices."""
    anios = range(contraste.INICIO, x.respuesta + 1)
    filas = {f["anio"]: (f["ivu_proyecto"], f["ivu_banco_central"])
             for f in x.datos["contraste_concentrados"]}  # fmt: skip
    if set(filas) != set(anios) or any(
        not math.isclose(tabla, 100 * indice, abs_tol=1e-4)
        for a in anios
        for tabla, indice in zip(filas[a], x.concentrados(contraste.INICIO, a), strict=True)
    ):
        raise ErrorInforme("contraste/ no corresponde a estos índices: ejecuta make concentrados")
    con_fino = {f["anio"] for f in x.datos["contraste_cochilco"]}
    if faltan := [str(a) for a in range(x.inicio, x.respuesta + 1) if a not in con_fino]:
        raise ErrorInforme(f"Falta el cobre fino de {enumerar(faltan)} en contraste/cochilco.csv")


def revisar_lectura(x: Lector) -> None:
    """El texto del informe afirma esto. Si deja de cumplirse, hay que reescribirlo."""
    cobre, no_cobre, total = (
        x.partes(s, x.inicio + 1, x.respuesta) for s in ("Total cobre", "No cobre", "Total")
    )
    c26, n26 = (x.partes(s, x.final, x.final) for s in ("Total cobre", "No cobre"))

    def robusta(subindice: str, tramo: str = x.tramo) -> bool:
        return all(f["misma_lectura"] for f in x.variantes(subindice, tramo))

    signos = all(f["efecto_valor_unitario"] > 0 and f["efecto_cantidad"] > 0
                 for f in x.variantes("Total", x.tramo))  # fmt: skip
    respuesta = x.respuesta
    concentrados, acumulados = x.concentrados(2013, 2016), x.concentrados(2013, respuesta)
    medidas = {a: x.contraste_concentrados(a) for a in (2013, respuesta)}
    fino, equivalente = x.cobre_fino(), x.cantidad_equivalente()
    banco = x.banco_sobre_fino()
    ivu_no_cobre = x.ivu_por_calculo("No cobre")
    cambios = {s: x.cambio(s) for s in ("Total cobre", "Cobre refinado", "Concentrados de cobre",
                                        "No cobre", "Litio", "Total")}  # fmt: skip
    rango, otros = x.rango_deflactado("No cobre"), x.rango_deflactado("No cobre", otros=True)
    parciales = {s: x.deflactado(s, x.final) for s in ("Total cobre", "No cobre", "Total")}
    central = {v: x.contraste("Banco Central", "Total", v) for v in (PRINCIPAL, TODOS)}
    refinado, mineral = x.cobre("Cobre refinado"), x.cobre("Concentrados de cobre")
    registro = max(refinado, key=lambda f: abs(f["diferencia_con_todos"]))
    neto, bruto = (
        x.concentrado_por_tonelada(2016, p) / x.concentrado_por_tonelada(2013, p)
        for p in ("peso_neto_t", "peso_bruto_t")
    )
    afirmaciones = {
        "en cobre domina el valor unitario, en todas las variantes":
            cobre["valor_unitario"] > cobre["cantidad"] > 0 and robusta("Total cobre"),
        "en no cobre domina la cantidad, en todas las variantes":
            no_cobre["cantidad"] > no_cobre["valor_unitario"] > 0
            and all(f["efecto_cantidad"] > max(f["efecto_valor_unitario"], 0)
                    for f in x.variantes("No cobre", x.tramo)),
        "solo la fórmula de Bennet cambia el signo del valor unitario de no cobre":
            x.cambian("No cobre", x.tramo) == [BENNET]
            and x.variante("No cobre", BENNET)["efecto_valor_unitario"] < 0,
        "según la fórmula, el índice de no cobre termina bajo o sobre 100":
            min(ivu_no_cobre) < 100 < max(ivu_no_cobre),
        "deflactado, el cobre crece mucho menos que en dólares FOB, con cualquier cálculo":
            0 < x.rango_deflactado("Total cobre")[1] < cambios["Total cobre"][0] / 3,
        "deflactado, no cobre crece parecido a los dólares FOB, y menos con los otros cálculos":
            abs(cambios["No cobre"][1] - cambios["No cobre"][0]) < 0.05
            and math.isclose(rango[1], cambios["No cobre"][1], abs_tol=1e-4)
            and 0.25 < otros[0] < otros[1] < rango[1] - 0.05,
        "con todos los registros, no cobre deflactado no crece":
            -0.05 < x.cambio("No cobre", TODOS)[1] < 0,
        "deflactado, el refinado baja y los concentrados suben, ambos menos que en dólares":
            cambios["Cobre refinado"][1] < cambios["Cobre refinado"][0] < 0
            < cambios["Concentrados de cobre"][1] < cambios["Concentrados de cobre"][0],
        "en 2026 el cobre deflactado baja, no cobre sube y el total sube poco":
            parciales["Total cobre"]["variacion_deflactada"] < 0
            < parciales["Total"]["variacion_deflactada"] < 0.05
            < parciales["No cobre"]["variacion_deflactada"],
        "el índice del oro tiene aviso todos los años y baja":
            x.avisos("Oro") == x.respuesta - x.inicio
            and x.deflactado("Oro", x.respuesta)["ivu"] < 100,
        "en el total ambos efectos son positivos y su orden no es robusto":
            signos and not robusta("Total") and total["cantidad"] > total["valor_unitario"],
        "desde cualquier año de inicio, en cobre pesa más el valor unitario":
            set(x.domina("Total cobre").values()) == {"valor_unitario"},
        "desde 2012 a 2019, en no cobre pesa más la cantidad":
            {x.domina("No cobre")[a] for a in range(2012, 2020)} == {"cantidad"},
        "en el total pesa más la cantidad desde 2012 y el valor unitario desde 2013 a 2021":
            x.domina("Total")[2012] == "cantidad"
            and {x.domina("Total")[a] for a in range(2013, 2022)} == {"valor_unitario"},
        "el cobre fue más caro en 2012 que en cada año de 2013 a 2020":
            x.precio_cobre(2012) > max(x.precio_cobre(a) for a in range(2013, 2021)),
        "en el tramo parcial el cobre sube por valor unitario y baja en cantidad":
            c26["valor_unitario"] > 0 > c26["cantidad"] and robusta("Total cobre", x.tramo_final),
        "en el tramo parcial ambos efectos de no cobre son positivos y domina el valor unitario":
            n26["valor_unitario"] > n26["cantidad"] > 0 and robusta("No cobre", x.tramo_final),
        "la cantidad de refinado baja y la de concentrados sube":
            x.indice("Cobre refinado", respuesta)["cantidad_encadenada"] < 100
            < x.indice("Concentrados de cobre", respuesta)["cantidad_encadenada"],
        "Laspeyres y Paasche se alejan en ningún año de cobre y en la mayoría de no cobre":
            not x.marcados("Total cobre", PRINCIPAL)
            and 2 * len(x.marcados("No cobre", PRINCIPAL)) > x.final - x.inicio,
        "sin celdas atípicas, Laspeyres y Paasche se alejan en un solo año de no cobre":
            len(x.marcados("No cobre", SIN_CELDAS)) == 1,
        "sin registros atípicos el total se acerca al índice del Banco Central":
            central[PRINCIPAL]["correlacion"] > 0.9 > central[TODOS]["correlacion"]
            and central[PRINCIPAL]["distancia_media_absoluta"]
            < central[TODOS]["distancia_media_absoluta"] / 2,
        "en concentrados el valor unitario baja más que el índice del Banco Central en 2013-2016":
            concentrados[0] < concentrados[1] < 1,
        "la mayor parte de la distancia de los concentrados se forma entre 2013 y 2016":
            math.log(concentrados[1] / concentrados[0])
            > math.log(acumulados[1] / acumulados[0]) / 2,
        "el índice de concentrados sube menos que el del Banco Central hasta el año final":
            1 < acumulados[0] < acumulados[1],
        "medida con el precio internacional, la cantidad de concentrados sube menos":
            1 < x.variante("Concentrados de cobre", PRECIO_COBRE)["cantidad"]
            < x.indice("Concentrados de cobre", respuesta)["cantidad_encadenada"] / 100,
        "el cobre fino de los concentrados crece menos que su cantidad desde el año inicial":
            1 < fino[respuesta]
            < x.indice("Concentrados de cobre", respuesta)["cantidad_encadenada"] / 100,
        "con el precio internacional, la cantidad solo iguala al cobre fino en el año final":
            abs(equivalente[respuesta] / fino[respuesta] - 1) < 0.01
            and all(equivalente[a] / fino[a] < 0.99 for a in range(x.inicio + 1, respuesta)),
        "con todos los registros, el refinado se aleja más en septiembre de 2013, y sin atípicos no":
            (registro["anio"], registro["mes"], registro["registros_atipicos"]) == (2013, 9, 2)
            and registro["diferencia_con_todos"] < 0 and abs(registro["diferencia"]) < 0.02,
        "los tres meses más alejados del refinado tienen precio provisorio":
            [(f["anio"], f["mes"]) for f in refinado[:3]] == [(2026, 11), (2020, 12), (2025, 12)]
            and all(f["causa"] == cobre_mes.PROVISORIO for f in refinado[:3])
            and refinado[0]["diferencia"] > 0 > max(f["diferencia"] for f in refinado[1:3]),
        "enero de 2015 y abril de 2020 son los meses de mayor diferencia en concentrados":
            [(f["anio"], f["mes"], f["causa"]) for f in mineral[:2]]
            == [(2015, 1, cobre_mes.SIN_CAUSA), (2020, 4, cobre_mes.POSTERIOR)]
            and mineral[0]["diferencia"] > 0 and mineral[1]["diferencia"] > 0,
        "abril de 2022 queda bajo el precio en concentrados, antes de una baja":
            x.cobre_mes("Concentrados de cobre", 2022, 4)["diferencia"] < 0
            and x.cobre_mes("Concentrados de cobre", 2022, 4)["causa"] == cobre_mes.POSTERIOR,
        "el refinado provisorio sigue el precio del mes anterior":
            x.correlacion_precio("Cobre refinado", -1, provisorio=True) > 0.9,
        "la diferencia sigue al primer mes en refinado y al tercero en concentrados":
            (x.mejor_plazo("Cobre refinado"), x.mejor_plazo("Concentrados de cobre")) == (1, 3),
        "el peso neto de los concentrados se acerca al bruto entre 2013 y 2016":
            neto < bruto,
        "en 2013, cerca de la mitad del peso de los concentrados se declaraba seco":
            0.4 < medidas[2013]["parte_seca"] < 0.55,
        "las tres diferencias de medición cierran la mayor parte de la distancia y queda un resto":
            min(x.parte_distancia(p)[0] for p in ("peso", "precio_definitivo", "ley")) > 0
            and 0 < x.parte_distancia("sin_causa")[0] < x.parte_distancia("sin_causa")[1] < 0.5,
        "con el precio definitivo estimado, el valor de los concentrados sube en el año final":
            0 < medidas[respuesta]["alza_definitivo_min"] < medidas[respuesta]["alza_definitivo_max"],
        "el cobre fino de los concentrados crece menos que su peso bruto":
            1 < medidas[respuesta]["cobre_fino_t"] / medidas[2013]["cobre_fino_t"]
            < medidas[respuesta]["peso_bruto_t"] / medidas[2013]["peso_bruto_t"],
        "desde 2016 los concentrados que publica el Banco Central se alejan del cobre fino":
            banco["despues"][1] < banco["antes"][0],
        "las tres categorías con mayor efecto cantidad son cerezas, litio y salmones":
            [c["categoria"] for c in sorted(x.categorias(), key=lambda c: -c["cantidad"])[:3]]
            == ["Cerezas", "Litio", "Salmones y truchas"],
        "el litio tiene efecto valor unitario negativo y efecto cantidad positivo":
            next(c["valor_unitario"] < 0 < c["cantidad"] for c in x.categorias()
                 if c["categoria"] == "Litio"),
    }  # fmt: skip
    if falsas := [texto for texto, cierta in afirmaciones.items() if not cierta]:
        raise ErrorInforme("Los datos ya no sostienen el texto del informe: " + "; ".join(falsas))


def variables(x: Lector, parametros: dict[str, Any], corte: str) -> dict[str, str]:
    """Cada cifra propia que aparece en el texto."""
    v: dict[str, str] = {"corte": corte}
    v["ultimo_mes"] = MESES[parametros["periodo"]["ultimo_mes_anio_final"] - 1]
    for clave, subindice in (("cobre", "Total cobre"), ("nocobre", "No cobre"), ("total", "Total")):
        for sufijo, desde, hasta in (
            ("", x.inicio + 1, x.respuesta), ("_parcial", x.final, x.final),
        ):  # fmt: skip
            p = x.partes(subindice, desde, hasta)
            v[f"{clave}_var{sufijo}"] = mm(p["variacion"])
            v[f"{clave}_vu{sufijo}"] = mm(p["valor_unitario"])
            v[f"{clave}_q{sufijo}"] = mm(p["cantidad"])
            v[f"{clave}_vu_pct{sufijo}"] = pct(p["valor_unitario"] / p["variacion"])
            v[f"{clave}_q_pct{sufijo}"] = pct(p["cantidad"] / p["variacion"])
        p = x.partes(subindice, x.inicio + 1, x.respuesta)
        sin_explicar, p_total = p["sin_celda_comparable"] + p["no_descomponible"], p["variacion"]
        v[f"{clave}_sin_explicar_pct"] = pct(sin_explicar / p_total)
        for campo, corto in (("efecto_valor_unitario", "vu"), ("efecto_cantidad", "q")):
            minimo, maximo = x.rango(subindice, campo, x.tramo)
            v[f"{clave}_{corto}_min"], v[f"{clave}_{corto}_max"] = mm(minimo), mm(maximo)
    grupos = (("cobre", "Cobre"), ("nocobre", "No cobre"), ("total", "Total"))
    for clave, grupo in grupos:
        for anio in (x.inicio, x.respuesta, x.final):
            v[f"{clave}_fob_{anio}"] = mm(x.exportado(grupo, anio)["fob_usd"])
        f = x.exportado(grupo, x.final)
        cambio = f["fob_usd"] / f["fob_mismos_meses_anio_anterior_usd"] - 1
        v[f"{clave}_alza_parcial"] = pct(cambio)
    parcial = x.indice("Total cobre", x.final)
    v["cobre_ivu_parcial"] = pct(parcial["fisher"] - 1)
    v["cobre_cantidad_parcial"] = pct(1 - parcial["indice_cantidad"])
    refinado = x.indice("Cobre refinado", x.respuesta)["cantidad_encadenada"]
    concentrados = x.indice("Concentrados de cobre", x.respuesta)["cantidad_encadenada"]
    v["refinado_baja"] = pct(1 - refinado / 100)
    v["concentrados_alza"] = pct(concentrados / 100 - 1)
    for clave, variante in (("", PRINCIPAL), ("_todos", TODOS), ("_celdas", SIN_CELDAS)):
        i = x.indice("No cobre", x.respuesta, variante)
        v[f"nocobre_ivu{clave}"] = numero(i["ivu_encadenado"])
        v[f"nocobre_cantidad{clave}"] = numero(i["cantidad_encadenada"])
    ivu_no_cobre = x.ivu_por_calculo("No cobre")
    v["nocobre_ivu_min"], v["nocobre_ivu_max"] = (
        numero(f(ivu_no_cobre)) for f in (min, max)
    )
    v["nocobre_ivu_sin_oro"] = numero(100 * x.sin_producto("No cobre", "Oro")["ivu"])
    v["cobre_ivu"] = numero(x.indice("Total cobre", x.respuesta)["ivu_encadenado"])
    directa = {f["subindice"]: f for f in x.datos["directa"] if f["variante"] == PRINCIPAL}
    v["cobre_ivu_directo"] = numero(100 * directa["Total cobre"]["ivu_directo"])
    v["nocobre_ivu_directo"] = numero(100 * directa["No cobre"]["ivu_directo"])
    v["eslabones"] = str(x.final - x.inicio)
    v["marcados"] = str(len(x.marcados("No cobre", PRINCIPAL)))
    v["marcados_celdas"] = enumerar([str(a) for a in x.marcados("No cobre", SIN_CELDAS)])
    v["nocobre_anios_inestables"] = str(
        sum(bool(x.cambian("No cobre", f"{a - 1}–{a}")) for a in range(x.inicio + 1, x.final + 1))
    )
    v["total_variantes_opuestas"] = str(len(x.cambian("Total", x.tramo)))
    v["variantes"] = str(len(x.variantes("Total", x.tramo)) - 1)
    for clave, subindice in (("cobre", "Total cobre"), ("concentrados", "Concentrados de cobre")):
        f = x.variante(subindice, PRECIO_COBRE)
        v[f"{clave}_vu_equivalente"] = mm(f["efecto_valor_unitario"])
        v[f"{clave}_q_equivalente"] = mm(f["efecto_cantidad"])
        v[f"{clave}_alza_equivalente"] = pct(f["cantidad"] - 1)
    v["cobre_vu_pct_directo"] = pct(
        x.variante("Total cobre", DIRECTA)["efecto_valor_unitario"]
        / x.partes("Total cobre", x.inicio + 1, x.respuesta)["variacion"]
    )
    v["nocobre_vu_bennet"] = mm(x.variante("No cobre", BENNET)["efecto_valor_unitario"])
    registros, parte = x.atipico()
    v["atipico_registros"], v["atipico_pct"] = numero(registros, 0), pct(parte, 1)
    v["atipico_cobre_pct"] = pct(x.atipico(no_cobre=False)[1], 1)
    v["atipico_nocobre_pct"] = pct(x.atipico(no_cobre=True)[1], 1)
    v["provisorio_respuesta"] = pct(x.provisorio(x.respuesta, 2))
    v["provisorio_final"] = pct(x.provisorio(x.final, 2))
    for c in x.categorias():
        if c["categoria"] == "Litio":
            v["litio_vu"], v["litio_q"] = mm(c["valor_unitario"]), mm(c["cantidad"])
    for fila in x.datos["contrastes"]:
        if fila["fuente"] == "Banco Mundial" and fila["variante"] == PRINCIPAL:
            v["bm_correlacion"] = numero(fila["correlacion"], 2)
    propio, central = x.concentrados(2013, 2016)
    v["concentrados_baja"], v["concentrados_baja_bc"] = pct(1 - propio), pct(1 - central)
    propio, central = x.concentrados(2013, x.respuesta)
    v["concentrados_sube"], v["concentrados_sube_bc"] = pct(propio - 1), pct(central - 1)
    v |= variables_cobre(x) | variables_deflactado(x) | variables_contraste(x)
    coberturas = [
        min(f["cobertura_anterior"], f["cobertura_actual"])
        for f in x.datos["descomposicion"]
        if f["subindice"] == "No cobre" and f["variante"] == PRINCIPAL
    ]  # fmt: skip
    v["cobertura_min"] = pct(min(coberturas))
    return v


def variables_deflactado(x: Lector) -> dict[str, str]:
    """Cambios en dólares FOB y deflactados por el índice de valor unitario."""
    v = {"total_deflactado": mm(x.deflactado("Total", x.respuesta)["fob_deflactado_usd"])}
    for clave, nombre in (("cobre", "Total cobre"), ("nocobre", "No cobre"), ("total", "Total")):
        fob, real = x.cambio(nombre)
        minimo, maximo = x.rango_deflactado(nombre)
        v[f"{clave}_cambio_fob"], v[f"{clave}_cambio_deflactado"] = pct(fob), pct(real)
        v[f"{clave}_deflactado_min"], v[f"{clave}_deflactado_max"] = pct(minimo), pct(maximo)
        v[f"{clave}_deflactado_todos"] = pct(x.cambio(nombre, TODOS)[1])
        parcial = x.deflactado(nombre, x.final)["variacion_deflactada"]
        v[f"{clave}_deflactado_parcial"] = pct(abs(parcial))
    v["nocobre_otros_min"], v["nocobre_otros_max"] = map(
        pct, x.rango_deflactado("No cobre", otros=True)
    )
    serie = [x.deflactado("Total cobre", a)["fob_deflactado_usd"] / 1e9
             for a in range(x.inicio, x.respuesta + 1)]  # fmt: skip
    v["cobre_deflactado_piso"], v["cobre_deflactado_techo"] = (
        numero(f(serie), 0) for f in (min, max)
    )
    oro = {f["anio"]: f["valor"] for f in x.datos["comparables"]
           if (f["comparable"], f["fuente"]) == ("Oro", "Banco Mundial")}  # fmt: skip
    v["oro_precio"] = pct(oro[x.respuesta] / oro[x.inicio] - 1)
    v["valor_principal"] = numero(VALOR_PRINCIPAL / 1e6, 0)
    v["avisos_posibles"] = str(x.respuesta - x.inicio)
    return v


def variables_cobre(x: Lector) -> dict[str, str]:
    """Cifras de la comparación mensual con el precio internacional."""
    v = {"cobre_mayores": str(tablero.MESES_DESTACADOS)}
    for clave, producto in (
        ("refinado", "Cobre refinado"), ("concentrados", "Concentrados de cobre"),
    ):  # fmt: skip
        filas = x.cobre(producto)
        v[f"{clave}_dif_media"] = pct(statistics.fmean(abs(f["diferencia"]) for f in filas), 1)
        v[f"{clave}_dif_meses"] = str(sum(abs(f["diferencia"]) > 0.05 for f in filas))
        mayores = [f["causa"] for f in filas[: tablero.MESES_DESTACADOS]]
        v[f"{clave}_con_causa"] = str(sum(c != cobre_mes.SIN_CAUSA for c in mayores))
        v["cobre_meses"] = str(len(filas))
    refinado, mineral = x.cobre("Cobre refinado"), "Concentrados de cobre"
    # Mes que más se aleja con todos los registros: un registro que la regla excluye.
    mes = max(refinado, key=lambda f: abs(f["diferencia_con_todos"]))
    v["registro_dif"] = pct(abs(mes["diferencia_con_todos"]), 1)
    v["registro_sin"] = pct(abs(mes["diferencia"]), 1)
    v["registro_t"] = numero(mes["peso_neto_atipico_t"], 0)
    v["registro_fob"] = numero(mes["fob_atipico_usd"] / 1e3, 0)
    for i, f in enumerate(refinado[:3], start=1):
        v[f"provisorio_{i}"] = pct(abs(f["diferencia"]), 1)
    v["correlacion_provisoria"] = numero(
        x.correlacion_precio("Cobre refinado", -1, provisorio=True), 2
    )
    v["correlacion_refinado"] = numero(x.correlacion_precio("Cobre refinado", 1), 2)
    v["correlacion_concentrados"] = numero(x.correlacion_precio(mineral, 3), 2)
    for clave, anio, m in (("2015_01", 2015, 1), ("2020_04", 2020, 4), ("2022_04", 2022, 4)):
        f = x.cobre_mes(mineral, anio, m)
        v[f"concentrados_{clave}"] = pct(abs(f["diferencia"]), 1)
        v[f"concentrados_{clave}_despues"] = pct(abs(f["cambio_precio_posterior"]), 1)
    neto, bruto = ({a: x.concentrado_por_tonelada(a, p) for a in (2013, 2016)}
                   for p in ("peso_neto_t", "peso_bruto_t"))  # fmt: skip
    v["neto_bruto_2013"], v["neto_bruto_2016"] = (pct(bruto[a] / neto[a], 1) for a in (2013, 2016))
    v["precio_baja_2016"] = pct(1 - x.precio_cobre(2016) / x.precio_cobre(2013))
    return v


def variables_contraste(x: Lector) -> dict[str, str]:
    """Cobre fino de los concentrados y reparto de su distancia con el Banco Central."""
    v = {}
    for clave in ("peso", "ley"):
        v[f"distancia_{clave}"] = pct(x.parte_distancia(clave)[0])
    resto = x.parte_distancia("sin_causa")
    extremos = {
        "distancia_definitivo": x.parte_distancia("precio_definitivo"),
        "distancia_resto": resto,
        "distancia_medicion": (1 - resto[1], 1 - resto[0]),
        **{f"banco_fino_{tramo}": partes for tramo, partes in x.banco_sobre_fino().items()},
    }
    antes, ahora = (x.contraste_concentrados(a) for a in (contraste.INICIO, x.respuesta))
    extremos["concentrados_definitivo"] = tuple(
        ahora[f"alza_definitivo_{e}"] for e in ("min", "max")
    )
    for clave, (minimo, maximo) in extremos.items():
        v[f"{clave}_min"], v[f"{clave}_max"] = pct(minimo), pct(maximo)
    v["concentrados_sin_ajuste"] = pct(ahora["parte_sin_ajuste"])
    for clave, columna in (("fino", "cobre_fino_t"), ("bruto", "peso_bruto_t")):
        v[f"concentrados_{clave}_alza"] = pct(ahora[columna] / antes[columna] - 1)
    fino, equivalente = x.cobre_fino(), x.cantidad_equivalente()
    v["concentrados_fino_alza_total"] = pct(fino[x.respuesta] - 1)
    v["concentrados_equivalente_dista"] = pct(1 - min(equivalente[a] / fino[a] for a in fino))
    return v


def cuadros(x: Lector) -> dict[str, str]:
    grupos = {"Cobre": "Total cobre", "No cobre": "No cobre", "Total": "Total"}
    nombres = {
        "variacion": "**Variación**",
        "valor_unitario": "Valor unitario",
        "cantidad": "Cantidad",
        "nuevos_discontinuados": "Códigos nuevos o discontinuados",
        "sin_celda_comparable": "Sin celda comparable",
        "registros_atipicos": "Registros atípicos",
        "no_descomponible": "No descomponible",
    }

    def partes(desde: int, hasta: int) -> str:
        columnas = [x.partes(s, desde, hasta) for s in grupos.values()]
        filas = []
        for campo, nombre in nombres.items():
            celdas = [mm(c[campo]) for c in columnas]
            if campo == "variacion":
                celdas = [f"**{c}**" for c in celdas]
            else:
                celdas = [f"{t} ({pct(c[campo] / c['variacion'])})"
                          for t, c in zip(celdas, columnas, strict=True)]  # fmt: skip
            filas.append([nombre, *celdas])
        return cuadro(["US$ MM", *grupos], filas)

    variantes = []
    for f in x.variantes("Total", x.tramo):
        fila = [f["variante"][0].upper() + f["variante"][1:]]
        for s in grupos.values():
            g = next(v for v in x.datos["variantes"]
                     if (v["subindice"], v["tramo"], v["variante"]) == (s, x.tramo, f["variante"]))
            fila += [mm(g["efecto_valor_unitario"]), mm(g["efecto_cantidad"])]  # fmt: skip
        variantes.append(fila)
    variantes.sort(key=lambda f: f[0] != "Principal")
    series = [("Cobre refinado", PRINCIPAL), ("Concentrados de cobre", PRINCIPAL),
              ("Total cobre", PRINCIPAL), ("No cobre", PRINCIPAL), ("Total", PRINCIPAL),
              ("No cobre", TODOS), ("Total", TODOS)]  # fmt: skip
    titulos = ["Refinado", "Concentrados", "Cobre", "No cobre", "Total",
               "No cobre con todos los registros", "Total con todos los registros"]  # fmt: skip

    def serie(campo: str) -> str:
        return cuadro(["Año", *titulos], [
            [str(a), *(numero(x.indice(s, a, v)[campo]) for s, v in series)]
            for a in range(x.inicio + 1, x.final + 1)
        ])  # fmt: skip

    inicios = [x.inicios(s) for s in grupos.values()]
    desde = [
        [str(a), *(mm(i[a][e]) for i in inicios for e in ("valor_unitario", "cantidad"))]
        for a in inicios[0]
    ]
    pares = [f"{g}: {e}" for g in grupos for e in ("valor unitario", "cantidad")]
    pedidos = [("Banco Mundial", "Cobre refinado", PRINCIPAL, "Cobre refinado"),
               ("Banco Central", "Cobre refinado", PRINCIPAL, "Cobre refinado"),
               ("Banco Central", "Concentrados de cobre", PRINCIPAL, "Concentrados"),
               ("Banco Central", "Total cobre", PRINCIPAL, "Cobre"),
               ("Banco Central", "Total", PRINCIPAL, "Total"),
               ("Banco Central", "Total", TODOS, "Total con todos los registros")]  # fmt: skip
    filas = []
    for fuente, subindice, variante, nombre in pedidos:
        f = x.contraste(fuente, subindice, variante)
        filas.append([f"{nombre} ({fuente})", numero(f["correlacion"], 2),
                      numero(f["distancia_media_absoluta"])])  # fmt: skip
    return {
        "respuesta": partes(x.inicio + 1, x.respuesta),
        "parcial": partes(x.final, x.final),
        **cuadros_deflactados(x, grupos),
        "variantes": cuadro(["Variante", *pares], variantes),
        "inicios": cuadro(["Año de inicio", *pares], desde),
        "indices_valor_unitario": serie("ivu_encadenado"),
        "indices_cantidad": serie("cantidad_encadenada"),
        "regla": cuadro(["Control", "Con todos los registros", "Sin registros atípicos"], _regla(x)),
        "contraste": cuadro(
            ["Índice y fuente", "Correlación", "Distancia media (puntos)"], filas),
    }  # fmt: skip


def cuadros_deflactados(x: Lector, grupos: dict[str, str]) -> dict[str, str]:
    """Dólares FOB y valor deflactado por el índice de valor unitario, a precios del inicio."""
    nombres = list(grupos.values())
    cambios = [x.cambio(n) for n in nombres]
    todos = [x.cambio(n, TODOS)[1] for n in nombres]
    fob = [[mm(x.deflactado(n, a)["fob_usd"]) for n in nombres] for a in (x.inicio, x.respuesta)]
    ahora = [x.deflactado(n, x.respuesta) for n in nombres]
    rangos = [" a ".join(map(pct, x.rango_deflactado(n))) for n in nombres]
    filas = [
        [f"Dólares FOB, {x.inicio}", *fob[0]],
        [f"Dólares FOB, {x.respuesta}", *fob[1]],
        ["**Cambio en dólares FOB**", *(f"**{pct(c)}**" for c, _ in cambios)],
        [f"Índice de valor unitario, {x.respuesta} ({x.inicio} = 100)",
         *(numero(f["ivu"]) for f in ahora)],
        [f"Valor deflactado, {x.respuesta}", *(mm(f["fob_deflactado_usd"]) for f in ahora)],
        ["**Cambio deflactado**", *(f"**{pct(c)}**" for _, c in cambios)],
        ["Rango según el cálculo", *rangos],
        ["Con todos los registros", *map(pct, todos)],
    ]  # fmt: skip

    finales = [x.deflactado(n, x.final) for n in nombres]
    parcial = [
        ["Dólares FOB", *(pct(f["variacion_fob"]) for f in finales)],
        ["Índice de valor unitario",
         *(pct(x.indice(n, x.final)["fisher"] - 1) for n in nombres)],
        ["**Valor deflactado**", *(f"**{pct(f['variacion_deflactada'])}**" for f in finales)],
        ["Valor deflactado, con todos los registros",
         *(pct(x.deflactado(n, x.final, TODOS)["variacion_deflactada"]) for n in nombres)],
    ]  # fmt: skip

    productos = []
    for nombre in x.principales():
        antes, despues = (x.deflactado(nombre, a) for a in (x.inicio, x.respuesta))
        dolares, real = x.cambio(nombre)
        productos.append([nombre, mm(antes["fob_usd"]), mm(despues["fob_usd"]), pct(dolares),
                          numero(despues["ivu"]), mm(despues["fob_deflactado_usd"]), pct(real),
                          str(x.avisos(nombre))])  # fmt: skip

    columnas = [(n, c, PRINCIPAL) for n in nombres for c in ("fob_usd", "fob_deflactado_usd")]
    columnas.append(("No cobre", "fob_deflactado_usd", TODOS))
    por_anio = [[str(a), *(mm(x.deflactado(n, a, v)[c]) for n, c, v in columnas)]
                for a in range(x.inicio, x.final + 1)]  # fmt: skip
    ultimo_mes = tablero.MESES_CORTOS[finales[0]["meses"] - 1]
    por_anio[-1][0] += f" (ene–{ultimo_mes})"
    pares = [f"{g}: {c}" for g in grupos for c in ("FOB", "deflactado")]
    return {
        "deflactado": cuadro(["US$ MM", *grupos], filas),
        "deflactado_parcial": cuadro(
            [f"Cambio frente a los mismos meses de {x.respuesta}", *grupos], parcial),
        "deflactado_productos": cuadro(
            ["Producto", f"FOB {x.inicio}", f"FOB {x.respuesta}", "Cambio FOB",
             f"Índice {x.respuesta}", f"Deflactado {x.respuesta}", "Cambio deflactado",
             "Años con aviso"], productos),
        "deflactado_anual": cuadro(
            ["Año", *pares, "No cobre: deflactado con todos los registros"], por_anio),
    }  # fmt: skip


def _regla(x: Lector) -> list[list[str]]:
    """Controles de calidad con y sin la regla de registros atípicos."""
    usadas = (TODOS, PRINCIPAL)
    razones = [
        max(f["laspeyres"] / f["paasche"] for f in x.datos["indices"]
            if (f["subindice"], f["variante"]) == ("No cobre", v))
        for v in usadas
    ]  # fmt: skip
    distancias = {(f["variante"], f["subindice"]): f["distancia"] for f in x.datos["directa"]}
    central = [x.contraste("Banco Central", "Total", v) for v in usadas]
    refinado = x.cobre("Cobre refinado")
    eslabones = x.final - x.inicio
    return [
        ["Años de no cobre con Laspeyres y Paasche a más de 5%",
         *(f"{len(x.marcados('No cobre', v))} de {eslabones}" for v in usadas)],
        ["Mayor razón entre Laspeyres y Paasche, no cobre", *(numero(r, 2) for r in razones)],
        ["Distancia entre el índice encadenado y el directo, no cobre",
         *(pct(distancias[v, "No cobre"], 1) for v in usadas)],
        ["Correlación del total con el Banco Central",
         *(numero(f["correlacion"], 2) for f in central)],
        ["Distancia media del total con el Banco Central, en puntos",
         *(numero(f["distancia_media_absoluta"]) for f in central)],
        ["Diferencia media mensual del refinado con el precio internacional",
         *(pct(statistics.fmean(abs(f[c]) for f in refinado), 1)
           for c in ("diferencia_con_todos", "diferencia"))],
    ]  # fmt: skip


def revisar_texto(texto: str, cifras: dict[str, str], incluidos: set[str]) -> None:
    """Todo lo que el informe pide debe existir."""
    pedidas = set(re.findall(r"\{\{<\s*var\s+([\w.]+)\s*>\}\}", texto))
    archivos = set(re.findall(r"\{\{<\s*include\s+_cuadros/(\w+)\.md\s*>\}\}", texto))
    imagenes = set(re.findall(r"\(graficos/(\w+)\.svg\)", texto))
    esperadas = {n + s for n in graficos.GRAFICOS for s in ("", "_angosto")}
    if faltan := sorted((pedidas - set(cifras)) | (archivos - incluidos) | (imagenes - esperadas)):
        raise ErrorInforme(f"El informe usa elementos que no existen: {', '.join(faltan)}")


def preparar(
    parametros: dict[str, Any],
    indicadores: Path,
    manifiesto: Path,
    carpeta: Path,
    carpeta_contraste: Path,
    comparables: list[dict[str, Any]],
) -> list[str]:
    """Deja en informe/ todo lo que Quarto necesita. Devuelve las tablas que cambiaron."""
    datos, cambios = publicar_datos(indicadores, carpeta / "datos")
    x = Lector(datos | contraste.leer_tablas(carpeta_contraste), parametros)
    revisar_contraste(x)
    revisar_lectura(x)
    registros = descarga.vigentes(descarga.leer_manifiesto(manifiesto))
    fecha = max(f["fecha_descarga_utc"] for c, f in registros.items() if c.startswith("salidas_"))
    anio, mes, dia = fecha[:10].split("-")
    cifras = variables(x, parametros, f"{int(dia)} de {MESES[int(mes) - 1]} de {anio}")
    tablas = cuadros(x)
    revisar_texto((carpeta / "informe.qmd").read_text(encoding="utf-8"), cifras, set(tablas))
    lineas = "".join(f'{clave}: "{valor}"\n' for clave, valor in sorted(cifras.items()))
    (carpeta / "_variables.yml").write_text(lineas, encoding="utf-8")
    (carpeta / "_cuadros").mkdir(exist_ok=True)
    for nombre, tabla in tablas.items():
        (carpeta / "_cuadros" / f"{nombre}.md").write_text(tabla, encoding="utf-8")
    contenido = tablero.armar(datos, parametros, comparables, cifras["ultimo_mes"])
    (carpeta / "_tablero.html").write_text(tablero.pagina(contenido), encoding="utf-8")
    graficos.dibujar(datos | {"categorias_acumuladas": x.categorias()}, carpeta / "graficos")
    return cambios

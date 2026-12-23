"""Réplica independiente del resultado principal, desde los archivos de Aduanas.

Sigue el texto de METODOLOGIA_IVU.md. No importa el paquete expochile ni usa DuckDB u otra
librería: solo la biblioteca estándar de Python y bsdtar para abrir los archivos. Compara
su resultado con las tablas publicadas en informe/datos/ y termina con error si difieren.

    make replica
"""

import csv
import io
import math
import re
import statistics
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from array import array
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
CRUDOS = RAIZ / "data" / "crudos"
PUBLICADO = RAIZ / "informe" / "datos"

ANIOS = range(2012, 2027)
ULTIMO_MES = 11  # del último año
RESPUESTA = 2025
TIPOS = {"200", "201", "202", "203", "204", "205", "206", "207", "210", "211", "212", "213", "216"}
SERVICIOS = {"202", "203"}
GRUPO_C = {"84", "85", "86", "87", "88", "89", "90", "97", "00", "99"}
CATODOS = "74031100"
KILO = "6"
CONVERSIONES = {"4": (KILO, 1000.0), "7": (KILO, 0.001), "11": ("10", 12.0),
                "13": ("10", 1000.0), "3": ("20", 1000.0)}  # fmt: skip
TRIMESTRES = {"principal": {2013, 2014, 2015, 2016, 2017}, "con todos los registros": {2013, 2014}}
SUBINDICES = {
    "Cobre refinado": {"refinado"},
    "Concentrados de cobre": {"concentrados"},
    "Total cobre": {"refinado", "concentrados", "otro"},
    "No cobre": {"no cobre"},
    "Total": {"refinado", "concentrados", "otro", "no cobre"},
}
TOLERANCIA = 1e-6  # los índices se publican con seis decimales
LN2, LN20, LN100 = math.log(2), math.log(20), math.log(100)


# --- Lectura


def manifiesto() -> dict[str, Path]:
    """Última descarga de cada archivo."""
    with (RAIZ / "manifest" / "descargas.csv").open(encoding="utf-8") as archivo:
        filas = sorted(csv.DictReader(archivo), key=lambda f: f["fecha_descarga_utc"])
    return {f["clave"]: CRUDOS / f["ruta"] for f in filas}


def numero(texto: str) -> float | None:
    return float(texto.replace(",", ".")) if texto.strip() else None


def registros(anio: int, ruta: Path):
    """Exportaciones de un año: mes, tipo, país, código, unidad, FOB, FOB original, bruto, cantidad."""
    if ruta.suffix.lower() == ".csv":
        entrada, proceso = ruta.open("rb"), None
    else:
        proceso = subprocess.Popen(["bsdtar", "-xOf", str(ruta)], stdout=subprocess.PIPE)
        entrada = proceso.stdout
    filas = csv.reader(io.TextIOWrapper(entrada, encoding="utf-8-sig", newline=""), delimiter=";")
    columna = {nombre.strip(): i for i, nombre in enumerate(next(filas))}
    ajustado = "FOBUS_AJUSTADO_IVV" if "FOBUS_AJUSTADO_IVV" in columna else "FOB_US_IVV"
    mes, tipo, pais, codigo, unidad, fob, original, bruto, cantidad = (
        columna[c] for c in ("MES", "COD_TIPO_OPERACION", "COD_PAIS_DESTINO", "ITEM_SA",
                             "COD_UNIDAD_MEDIDA", ajustado, "FOB_US_DUSLEG", "PESO_BRUTO_KG",
                             "CANTIDAD_MERCANCIA")
    )  # fmt: skip
    for f in filas:
        if f and f[tipo].strip() in TIPOS and f[fob].strip():
            base, factor = CONVERSIONES.get(f[unidad].strip(), (f[unidad].strip(), 1.0))
            q = numero(f[cantidad])
            yield (int(f[mes]), f[tipo].strip(), f[pais].strip(), f[codigo].strip(), base,
                   numero(f[fob]), numero(f[original]), numero(f[bruto]) or 0.0,
                   None if q is None else q * factor)  # fmt: skip
    entrada.close()
    if proceso and proceso.wait():
        raise RuntimeError(f"bsdtar no pudo leer {ruta}")


def evaluable(tipo: str, codigo: str, fob: float, cantidad: float | None) -> bool:
    return bool(codigo and tipo not in SERVICIOS and codigo[:2] not in GRUPO_C
                and fob > 0 and cantidad and cantidad > 0)  # fmt: skip


def hojas(ruta: Path) -> dict[str, list[list[str]]]:
    """Lee un xlsx con zipfile y XML."""
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    with zipfile.ZipFile(ruta) as z:
        textos = ["".join(t.text or "" for t in e.iter(f"{ns}t"))
                  for e in ET.fromstring(z.read("xl/sharedStrings.xml"))]  # fmt: skip
        destinos = {r.get("Id"): r.get("Target")
                    for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}  # fmt: skip
        salida = {}
        for hoja in ET.fromstring(z.read("xl/workbook.xml")).iter(f"{ns}sheet"):
            relacion = next(v for k, v in hoja.attrib.items() if k.endswith("}id"))
            filas = []
            nombre = "xl/" + destinos[relacion].removeprefix("/xl/")
            for fila in ET.fromstring(z.read(nombre)).iter(f"{ns}row"):
                valores: list[str] = []
                for celda in fila.iter(f"{ns}c"):
                    letras = re.match(r"[A-Z]+", celda.get("r")).group()
                    posicion = 0
                    for letra in letras:
                        posicion = posicion * 26 + ord(letra) - 64
                    valores += [""] * (posicion - 1 - len(valores))
                    v = celda.find(f"{ns}v")
                    texto = v.text if v is not None else "".join(
                        t.text or "" for t in celda.iter(f"{ns}t"))  # fmt: skip
                    valores.append(textos[int(texto)] if celda.get("t") == "s" else texto or "")
                filas.append(valores)
            salida[hoja.get("name")] = filas
    return salida


def codigo_arancel(texto: str) -> str | None:
    limpio = re.sub(r"[.\s]", "", texto)
    limpio = limpio.zfill(8) if limpio.isdigit() and len(limpio) == 7 else limpio
    return limpio if re.fullmatch(r"\d{8}", limpio) else None


def clasificador(ruta: Path) -> dict[str, str]:
    """Grupo de cada código según el clasificador de Aduanas."""
    filas = next(iter(hojas(ruta).values()))
    nombres = [c.strip().upper() for c in filas[0]]
    codigo, categoria = nombres.index("ARANCEL"), nombres.index("NIVEL 2 EXPORT V2")
    grupos = {}
    for fila in filas[1:]:
        if len(fila) > categoria and (c := codigo_arancel(fila[codigo])):
            nombre = fila[categoria].strip().lower()
            grupos[c] = ("refinado" if c.startswith("74031")
                         else "concentrados" if nombre == "minerales de cobre y sus concentrados"
                         else "otro" if nombre == "cobre" else "no cobre")  # fmt: skip
    return grupos


def familias(pares: set[tuple[str, str]]) -> dict[tuple[str, str], tuple[str, str]]:
    """(lado, código) -> (familia, tipo). La familia reúne los códigos vinculados."""
    vecinos = defaultdict(set)
    for viejo, nuevo in pares:
        vecinos["viejo", viejo].add(("nuevo", nuevo))
        vecinos["nuevo", nuevo].add(("viejo", viejo))
    salida: dict[tuple[str, str], tuple[str, str]] = {}
    for inicio in sorted(vecinos):
        if inicio in salida:
            continue
        grupo, cola = {inicio}, [inicio]
        while cola:
            for otro in vecinos[cola.pop()] - grupo:
                grupo.add(otro)
                cola.append(otro)
        viejos, nuevos = (sorted(c for lado, c in grupo if lado == x) for x in ("viejo", "nuevo"))
        tipo = f"{min(len(viejos), 2)} a {min(len(nuevos), 2)}"
        for nodo in grupo:
            salida[nodo] = (f"F{nuevos[0]}", tipo)
    return salida


# --- Regla de registros atípicos


def valores_unitarios(tarea: tuple[int, Path]):
    """ln(FOB / cantidad) de cada registro evaluable, por código, unidad y mes."""
    anio, ruta = tarea
    listas: dict[tuple[str, str], dict[int, array]] = defaultdict(lambda: defaultdict(lambda: array("d")))
    for mes, tipo, _, codigo, unidad, fob, _, _, cantidad in registros(anio, ruta):
        if evaluable(tipo, codigo, fob, cantidad):
            listas[codigo, unidad][anio * 12 + mes - 1].append(math.log(fob / cantidad))
    return {clave: dict(meses) for clave, meses in listas.items()}


def cuartiles(x: list[float]) -> tuple[float, float, float]:
    """Con interpolación lineal entre valores ordenados."""
    x = sorted(x)
    salida = []
    for p in (0.25, 0.5, 0.75):
        posicion = (len(x) - 1) * p
        i = int(posicion)
        salida.append(x[i] + (posicion - i) * (x[min(i + 1, len(x) - 1)] - x[i]))
    return tuple(salida)


def limites(meses: dict[int, array]) -> dict[int, tuple[float, float, float]]:
    """Límite inferior, mediana y límite superior de cada mes."""
    niveles = [lambda m: m, lambda m: m // 3, lambda m: m // 12, lambda m: 0]
    grupos = [defaultdict(list) for _ in niveles]
    for mes, valores in meses.items():
        for nivel, grupo in zip(niveles, grupos, strict=True):
            grupo[nivel(mes)].extend(valores)
    listos: dict[tuple[int, int], tuple[float, float, float]] = {}
    salida = {}
    for mes in meses:
        for i, (nivel, grupo) in enumerate(zip(niveles, grupos, strict=True)):
            if len(grupo[nivel(mes)]) >= 20:
                clave = (i, nivel(mes))
                if clave not in listos:
                    q1, m, q3 = cuartiles(grupo[nivel(mes)])
                    ancho = 3 * (q3 - q1)
                    listos[clave] = (max(min(q1 - ancho, m - LN2), m - LN100), m,
                                     min(max(q3 + ancho, m + LN2), m + LN100))  # fmt: skip
                salida[mes] = listos[clave]
                break
    return salida


def atipico(limite, unidad: str, fob: float, original: float | None, bruto: float, cantidad: float) -> bool:
    if unidad == KILO and bruto > 0 and cantidad > 2 * bruto:
        return True
    if limite is None:
        return False
    bajo, mediana, alto = limite
    x = math.log(fob / cantidad)
    if original and original > 0:
        ajuste = math.log(fob / original)
        if abs(ajuste) > LN20 and abs(x - mediana) > abs(x - ajuste - mediana):
            return True
    return x < bajo or x > alto


# --- Celdas de cada año


def resumir(tarea):
    """Suma cada año por código, país, mes y unidad, con y sin registros atípicos."""
    anio, ruta, tabla = tarea
    celdas = {v: defaultdict(lambda: [0.0] * 8) for v in TRIMESTRES}
    totales = defaultdict(float)
    for mes, tipo, pais, codigo, unidad, fob, original, bruto, cantidad in registros(anio, ruta):
        servicio = tipo in SERVICIOS
        fuera = evaluable(tipo, codigo, fob, cantidad) and atipico(
            tabla.get((codigo, unidad), {}).get(anio * 12 + mes - 1),
            unidad, fob, original, bruto, cantidad,
        )  # fmt: skip
        totales[mes, codigo, servicio, fuera] += fob
        if servicio or not codigo or codigo[:2] in GRUPO_C:
            continue
        q = cantidad or 0.0
        for variante, celda in celdas.items():
            if variante == "principal" and fuera:
                continue
            c = celda[codigo, pais, mes, unidad]
            c[0] += fob
            c[1] += q
            c[2] += bruto
            c[7] += bruto <= 0
            if q <= 0:
                c[6] += 1  # registros sin cantidad: toda la celda usará el peso bruto
            elif fob > 0:
                c[3] += 1
                c[4] += fob / q
                c[5] += (fob / q) ** 2
    return anio, {v: dict(c) for v, c in celdas.items()}, dict(totales)


# --- Cálculo de cada par de años


def media_logaritmica(a: float, b: float) -> float:
    # Con valores casi iguales, la división pierde toda la precisión.
    return (a + b) / 2 if math.isclose(a, b, rel_tol=1e-9) else (a - b) / math.log(a / b)


def eslabon(variante, actual, anteriores, actuales, vinculos, grupos):
    """Sumas de Fisher y efectos LMDI de cada grupo, sobre las celdas comparables."""
    limite = ULTIMO_MES if actual == ANIOS[-1] else 12

    def familia(lado: str, codigo: str) -> tuple[str, str]:
        return vinculos.get((lado, codigo), (codigo, "1 a 1"))

    # Unidad principal de cada código y grupo de cada familia.
    valor_unidad = defaultdict(float)
    grupo_de: dict[str, str] = {}
    for lado, celdas in (("viejo", anteriores), ("nuevo", actuales)):
        for (codigo, _, mes, unidad), c in celdas.items():
            if mes <= limite:
                valor_unidad[lado, codigo, unidad] += c[0]
                f = familia(lado, codigo)[0]
                if codigo in grupos and (lado == "nuevo" or f not in grupo_de):
                    grupo_de[f] = grupos[codigo]
    principales: dict[tuple[str, str], tuple[float, str]] = {}
    for (lado, codigo, unidad), v in valor_unidad.items():
        previo = principales.get((lado, codigo))
        if previo is None or (v, unidad) > previo:
            principales[lado, codigo] = (v, unidad)
    unidades = defaultdict(set)
    tipos = {}
    for (lado, codigo), (_, unidad) in principales.items():
        f, tipo = familia(lado, codigo)
        unidades[f].add(unidad)
        tipos[f] = tipo

    # Celdas: familia, país y período. Los cátodos no se separan por país.
    pares = [defaultdict(lambda: defaultdict(lambda: [0.0] * 8)) for _ in range(2)]
    for lado, celdas, destino in (("viejo", anteriores, pares[0]), ("nuevo", actuales, pares[1])):
        for (codigo, pais, mes, unidad), c in celdas.items():
            if mes > limite:
                continue
            f, _ = familia(lado, codigo)
            grupo = grupo_de.get(f, "no cobre")
            trimestral = grupo == "no cobre" and actual in TRIMESTRES[variante]
            clave = (f, "" if codigo == CATODOS else pais, (mes - 1) // 3 if trimestral else mes)
            suma = destino[clave][unidad]
            for i, x in enumerate(c):
                suma[i] += x

    # Las familias n a n deben ser homogéneas en ambos años.
    homogeneas = {}
    for f, tipo in tipos.items():
        if tipo == "2 a 2":
            homogeneas[f] = True
    for celdas in pares:
        valor, bueno = defaultdict(float), defaultdict(float)
        for (f, _, _), por_unidad in celdas.items():
            if f in homogeneas:
                v = math.fsum(c[0] for c in por_unidad.values())
                n = sum(c[3] for c in por_unidad.values())
                s1 = math.fsum(c[4] for c in por_unidad.values())
                s2 = math.fsum(c[5] for c in por_unidad.values())
                valor[f] += v
                if n > 1:
                    varianza = max(s2 - s1 * s1 / n, 0) / (n - 1)
                    if math.sqrt(varianza) / (s1 / n) <= 0.5:
                        bueno[f] += v
        for f in homogeneas:
            homogeneas[f] = homogeneas[f] and valor[f] > 0 and bueno[f] >= 0.8 * valor[f]

    sumas = defaultdict(lambda: [[] for _ in range(6)])
    for clave in pares[0].keys() & pares[1].keys():
        f = clave[0]
        antes, ahora = pares[0][clave], pares[1][clave]
        if len(unidades[f]) > 1 and tipos[f] != "1 a 1" or not homogeneas.get(f, True):
            continue
        if len(antes) != 1 or antes.keys() != ahora.keys():
            continue
        (v0, q0, b0, *_, sin_q0, sin_b0), (v1, q1, b1, *_, sin_q1, sin_b1) = (
            next(iter(c.values())) for c in (antes, ahora)
        )
        falta_cantidad, falta_peso = sin_q0 or sin_q1, sin_b0 or sin_b1
        if min(v0, v1) <= 0 or falta_cantidad and falta_peso:
            continue
        if falta_cantidad:
            q0, q1 = b0, b1
        elif variante == "principal" and not falta_peso:
            medida = abs(math.log((q1 / b1) / (q0 / b0))) > LN2
            unitario = abs(math.log((v1 / q1) / (v0 / q0))) > LN2
            por_kilo = abs(math.log((v1 / b1) / (v0 / b0))) < LN2
            if medida and unitario and por_kilo:
                q0, q1 = b0, b1
        r = (v1 / q1) / (v0 / q0)
        peso = media_logaritmica(v1, v0)
        terminos = (v0, v1, v0 * r, v1 / r, peso * math.log(r), peso * math.log(q1 / q0))
        for lista, x in zip(sumas[grupo_de.get(f, "no cobre")], terminos, strict=True):
            lista.append(x)
    return {g: [math.fsum(lista) for lista in listas] for g, listas in sumas.items()}


def version(anio: int) -> int:
    return 2012 if anio < 2017 else 2017 if anio < 2022 else 2022


def correlaciones(rutas: dict[str, Path]) -> dict[int, set[tuple[str, str]]]:
    """Pares (código anterior, código nuevo) de cada cambio de arancel."""
    pares: dict[int, set[tuple[str, str]]] = {2017: set(), 2020: set(), 2022: set()}
    for filas in hojas(rutas["correlacion_2012_2017_2020"]).values():
        for fila in filas:
            codigos = [codigo_arancel(c) for c in (*fila, "", "", "")[:3]]
            if codigos[0] and codigos[1]:
                pares[2017].add((codigos[0], codigos[1]))
            if codigos[1] and codigos[2]:
                pares[2020].add((codigos[1], codigos[2]))
    for nombre, filas in hojas(rutas["correlacion_2017_2022"]).items():
        for fila in filas:
            codigos = [c for c in map(codigo_arancel, fila) if c]
            if len(codigos) >= 2:
                pares[2022].add(tuple(codigos[:2] if nombre.startswith("2017") else codigos[1::-1]))
    return pares


def principal() -> int:
    rutas = manifiesto()
    tareas = [(a, rutas[f"salidas_{a}"]) for a in ANIOS]
    with ProcessPoolExecutor(max_workers=4) as grupo:
        juntas: dict[tuple[str, str], dict[int, array]] = defaultdict(dict)
        for listas in grupo.map(valores_unitarios, tareas):
            for clave, meses in listas.items():
                juntas[clave].update(meses)
        claves = list(juntas)
        tablas = dict(zip(claves, grupo.map(limites, juntas.values(), chunksize=200), strict=True))
        del juntas
        por_anio = [defaultdict(dict) for _ in ANIOS]
        for clave, meses in tablas.items():
            for mes, limite in meses.items():
                por_anio[mes // 12 - ANIOS[0]][clave][mes] = limite
        resumen = {
            anio: (celdas, totales) for anio, celdas, totales in grupo.map(
                resumir, [(a, r, dict(t)) for (a, r), t in zip(tareas, por_anio, strict=True)])
        }  # fmt: skip
    pares = correlaciones(rutas)
    grupos = {v: clasificador(rutas[f"clasificador_{v}"]) for v in (2012, 2017, 2022)}

    resultado = {}
    for variante in TRIMESTRES:
        for actual in ANIOS[1:]:
            vinculos = familias(pares[actual]) if actual in pares else {}
            vigentes = grupos[version(actual - 1)] | grupos[version(actual)]
            sumas = eslabon(variante, actual, resumen[actual - 1][0][variante],
                            resumen[actual][0][variante], vinculos, vigentes)  # fmt: skip
            for nombre, incluidos in SUBINDICES.items():
                partes = [sumas[g] for g in sorted(incluidos) if g in sumas]
                resultado[variante, nombre, actual] = [math.fsum(c) for c in zip(*partes, strict=True)]
    totales = {a: t for a, (_, t) in resumen.items()}
    return comparar(resultado, totales, exportado(totales, grupos))


def exportado(totales, grupos) -> dict[tuple[str, int], float]:
    """Valor FOB de cada grupo y año, con todos los registros. Los servicios son no cobre."""
    montos = defaultdict(list)
    for anio, partes in totales.items():
        vigente = grupos[version(anio)]
        for (_, codigo, servicio, _), fob in partes.items():
            propio = "no cobre" if servicio else vigente.get(codigo, "no cobre")
            for nombre, incluidos in SUBINDICES.items():
                if propio in incluidos:
                    montos[nombre, anio].append(fob)
    return {clave: math.fsum(lista) for clave, lista in montos.items()}


# --- Comparación con lo publicado


def leer(nombre: str) -> list[dict[str, str]]:
    with (PUBLICADO / f"{nombre}.csv").open(encoding="utf-8") as archivo:
        return list(csv.DictReader(archivo))


def comparar(resultado, totales, fob) -> int:
    peores = defaultdict(lambda: (0.0, ""))

    def anotar(que: str, propio: float, publicado: float, donde: str, escala: float) -> None:
        distancia = abs(propio - publicado) / escala
        if distancia >= peores[que][0]:
            peores[que] = (distancia, f"{donde}: réplica {propio:.6g}, publicado {publicado:.6g}")

    # Valor FOB dividido por el índice encadenado, con 2012 como base.
    for f in leer("valor_deflactado"):
        clave = (f["nombre"], int(f["anio"]))
        if clave in fob:
            anios = range(ANIOS[0] + 1, clave[1] + 1)
            sumas = [resultado[f["variante"], f["nombre"], a] for a in anios]
            indice = math.prod(math.sqrt(v0_r / v0 * v1 / v1_r) for v0, v1, v0_r, v1_r, *_ in sumas)
            for que, propio, columna in (
                ("Valor FOB", fob[clave], "fob_usd"),
                (f"Valor deflactado, {f['variante']}", fob[clave] / indice, "fob_deflactado_usd"),
            ):
                publicado = float(f[columna])
                anotar(que, propio, publicado, str(clave), publicado)
    atipicos = defaultdict(float)
    for f in leer("registros_atipicos"):
        if f["resultado"] in ("valor unitario", "ajuste de valor", "neto mayor que el bruto"):
            atipicos[int(f["anio"])] += float(f["fob_usd"])
    for anio, publicado in atipicos.items():
        propio = math.fsum(v for (_, _, _, fuera), v in totales[anio].items() if fuera)
        anotar("Valor atípico", propio, publicado, str(anio), publicado)
    for f in leer("indices"):
        clave = (f["variante"], f["subindice"], int(f["anio"]))
        if clave in resultado:
            v0, v1, v0_r, v1_r, _, _ = resultado[clave]
            fisher = math.sqrt(v0_r / v0 * v1 / v1_r)
            anotar(f"Fisher, {f['variante']}", fisher, float(f["fisher"]), str(clave), 1)
            anotar(f"Cantidad, {f['variante']}", v1 / v0 / fisher, float(f["indice_cantidad"]),
                   str(clave), 1)  # fmt: skip
    for f in leer("descomposicion"):
        clave = (f["variante"], f["subindice"], int(f["anio"]))
        if clave in resultado:
            for nombre, i in (("valor_unitario", 4), ("cantidad", 5)):
                anotar(f"Efecto {nombre}, {f['variante']}", resultado[clave][i], float(f[nombre]),
                       str(clave), float(f["fob_anterior"]))  # fmt: skip

    print(f"{'Cifra':<50}{'Mayor diferencia':>18}  Dónde")
    for que, (distancia, donde) in sorted(peores.items()):
        print(f"{que:<50}{distancia:>18.1e}  {donde}")
    print(f"\nEfectos 2012-{RESPUESTA}, en millones de US$")
    for nombre in ("Total cobre", "No cobre", "Total"):
        efectos = [math.fsum(resultado["principal", nombre, a][i] for a in range(2013, RESPUESTA + 1))
                   for i in (4, 5)]  # fmt: skip
        print(f"{nombre:<12} valor unitario {efectos[0] / 1e6:>9,.1f}   cantidad {efectos[1] / 1e6:>9,.1f}")
    distintas = [q for q, (d, _) in peores.items() if d > TOLERANCIA]
    print("\n" + (f"Difieren: {', '.join(distintas)}" if distintas else "La réplica coincide."))
    return int(bool(distintas))


if __name__ == "__main__":
    sys.exit(principal())

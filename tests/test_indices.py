"""Pruebas de los índices de la serie, con sumas pequeñas y conocidas."""

import math
import random

import pytest

from expochile import configuracion, indices, ivu
from expochile.indices import PRINCIPAL, Clave, Eslabon
from expochile.ivu import Celda

PARAMETROS = configuracion.cargar()


def _celdas(semilla: int, n: int = 6) -> list[Celda]:
    azar = random.Random(semilla)
    return [Celda(*(azar.uniform(1, 100) for _ in range(4))) for _ in range(n)]


def _eslabon(actual: int, por_mes: dict[int, list[Celda]]) -> Eslabon:
    """Todas las celdas en cobre refinado y en no cobre, con y sin litio."""
    atomos = {}
    grupos = [("Cobre refinado", False), ("Concentrados de cobre", False), ("Otro cobre", False),
              ("No cobre", False), ("No cobre", True)]  # fmt: skip
    for grupo, litio in grupos:
        for mes, celdas in por_mes.items():
            suma = ivu.acumular(ivu.terminos(c) for c in celdas)
            atomos[Clave(mes, grupo, litio, False, False)] = suma
    v0, v1 = (math.fsum(c[i] for cs in por_mes.values() for c in cs) for i in (0, 1))
    partes = {}
    for grupo, litio in grupos:
        partes[grupo, litio, "pareada"] = (v0, v1)
        partes[grupo, litio, "no descomponible"] = (5.0, 8.0)
        partes[grupo, litio, "nuevo o discontinuado"] = (0.0, 3.0)
        partes[grupo, litio, "servicio"] = (1.0, 2.0)
    todas = ivu.acumular(ivu.terminos(c) for cs in por_mes.values() for c in cs)
    productos = [("26030000", "Cobre", "Concentrados de cobre", todas)]
    return Eslabon(actual, {PRINCIPAL: atomos}, partes, productos)


def test_contribuciones_suman_la_variacion_del_fisher() -> None:
    partes = [ivu.terminos(c) for c in _celdas(1, 40)]
    total = ivu.acumular(partes)
    suma = math.fsum(ivu.contribucion(p, total) for p in partes)
    assert suma == pytest.approx(ivu.indice(total).fisher - 1, abs=1e-12)


def test_contribucion_coincide_con_la_formula_del_manual() -> None:
    """Ecuaciones 17.41 a 17.43, escritas con precios y cantidades."""
    celdas = _celdas(2)
    total = ivu.acumular(ivu.terminos(c) for c in celdas)
    ideal = ivu.indice(total).fisher
    for c in celdas:
        p0, p1 = c.v0 / c.q0, c.v1 / c.q1
        peso = (c.q0 / total.v0 + ideal**2 * c.q1 / total.v1) / (1 + ideal)
        assert ivu.contribucion(ivu.terminos(c), total) == pytest.approx(peso * (p1 - p0))


def test_agrupar_sumas_equivale_a_usar_todas_las_celdas() -> None:
    celdas = _celdas(3, 30)
    trozos = [ivu.acumular(ivu.terminos(c) for c in celdas[i::3]) for i in range(3)]
    assert ivu.indice(ivu.acumular(trozos)) == pytest.approx(ivu.fisher(celdas))


def test_relativo_externo_conserva_la_variacion_del_valor() -> None:
    celda = Celda(100, 150, 10, 12)
    s = ivu.terminos(celda, 1.1)
    assert s.valor_unitario + s.cantidad == pytest.approx(50)
    assert ivu.indice(s).fisher == pytest.approx(1.1)


def test_encadenado_multiplica_eslabones_y_marca_el_parcial() -> None:
    eslabones = [_eslabon(a, {1: _celdas(a)}) for a in (2013, 2014, 2026)]
    filas = [
        dict(zip(indices.COLUMNAS_ANUAL, f, strict=True))
        for f in indices.anual(eslabones, PARAMETROS)
        if f[:2] == (PRINCIPAL, "Total")
    ]
    producto = math.prod(f["fisher"] for f in filas)
    assert filas[-1]["ivu_encadenado"] == pytest.approx(100 * producto)
    assert [f["parcial"] for f in filas] == [False, False, True]
    assert all(f["fisher"] * f["indice_cantidad"] == pytest.approx(f["indice_valor"]) for f in filas)


def test_cinco_partes_suman_la_variacion() -> None:
    filas = indices.descomposicion([_eslabon(2013, {1: _celdas(4)})])
    fila = dict(zip(indices.COLUMNAS_DESCOMPOSICION, filas[0], strict=True))
    partes = ["valor_unitario", "cantidad", "nuevos_discontinuados", "sin_celda_comparable",
              "no_descomponible"]  # fmt: skip
    assert math.fsum(fila[p] for p in partes) == pytest.approx(fila["variacion"])
    # La variación de servicios (1) entra en no descomponible, junto a la propia (3).
    assert fila["no_descomponible"] == pytest.approx(4)


def test_partes_que_no_suman_detienen_el_calculo() -> None:
    eslabon = _eslabon(2013, {1: _celdas(4)})
    eslabon.partes["Cobre refinado", False, "pareada"] = (0.0, 1e6)
    with pytest.raises(AssertionError, match="no suman"):
        indices.descomposicion([eslabon])


def test_anio_movil_une_dos_eslabones() -> None:
    previo = {m: _celdas(m) for m in range(1, 13)}
    actual = {m: _celdas(100 + m) for m in range(1, 13)}
    filas = indices.mensual([_eslabon(2013, previo), _eslabon(2014, actual)])
    valores = {f[:5]: f[5] for f in filas}
    esperado = ivu.fisher([c for m in range(1, 5) for c in actual[m]]
                          + [c for m in range(5, 13) for c in previo[m]])  # fmt: skip
    clave = (PRINCIPAL, "Cobre refinado", "año móvil")
    assert valores[*clave, 2014, 4] == pytest.approx(esperado.fisher)
    # Diciembre equivale al eslabón anual. En 2013 no hay año móvil antes de diciembre.
    anual = ivu.fisher([c for cs in actual.values() for c in cs])
    assert valores[*clave, 2014, 12] == pytest.approx(anual.fisher)
    assert (*clave, 2013, 11) not in valores
    marzo = ivu.fisher(actual[3])
    assert valores[PRINCIPAL, "Cobre refinado", "12 meses", 2014, 3] == pytest.approx(marzo.fisher)


def test_robustez_detecta_un_cambio_de_lectura() -> None:
    eslabon = _eslabon(2013, {1: [Celda(100, 150, 10, 10.5)]})
    invertido = _eslabon(2013, {1: [Celda(100, 150, 10, 14)]}).escenarios[PRINCIPAL]
    eslabon.escenarios["peso bruto"] = invertido
    filas = indices.robustez(indices.anual([eslabon], PARAMETROS), PARAMETROS)
    lecturas = {f[2]: f[-1] for f in filas if f[:2] == ("Total", "2012–2013")}
    assert lecturas["peso bruto"] is False
    assert lecturas["sin atípicos"] is True


def test_variante_sin_celdas_queda_vacia() -> None:
    eslabon = _eslabon(2013, {1: _celdas(5)})
    atomos = eslabon.escenarios[PRINCIPAL]
    for clave in [c for c in atomos if c.grupo == "Otro cobre"]:
        atomos[clave._replace(grupo_b=True)] = atomos.pop(clave)
    filas = indices.robustez(indices.anual([eslabon], PARAMETROS), PARAMETROS)
    lecturas = {f[:3]: f[-1] for f in filas}
    assert ("Otro cobre", "2012–2013", "sin grupo B") not in lecturas
    assert lecturas["Otro cobre", "2012–2013", PRINCIPAL] is True


def test_contraste_compara_la_misma_variacion() -> None:
    mensual = indices.mensual([_eslabon(2014, {m: _celdas(m) for m in range(1, 13)})])
    precios = {(a, m): float(a - 2000 + m) for a in (2013, 2014) for m in range(1, 13)}
    central = {("Total cobre", 2013, 1): 100.0, ("Total cobre", 2014, 1): 110.0}
    filas = indices.contrastes(mensual, precios, central)
    propias = [f for f in filas if f[0] == PRINCIPAL]
    assert len([f for f in propias if f[1] == "Banco Mundial"]) == 12
    trimestre = [f for f in propias if f[1] == "Banco Central"]
    assert [f[-1] for f in trimestre] == [pytest.approx(1.1)]

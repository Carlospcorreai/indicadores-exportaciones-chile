"""Pruebas de la réplica independiente. La comparación completa es make replica."""

import ast
import importlib.util
import math
import sys

import pytest

from expochile import cli, familias

RUTA = cli.RAIZ / "replica" / "replica.py"


@pytest.fixture(scope="module")
def replica():
    especificacion = importlib.util.spec_from_file_location("replica", RUTA)
    modulo = importlib.util.module_from_spec(especificacion)
    especificacion.loader.exec_module(modulo)
    return modulo


def test_usa_solo_la_biblioteca_estandar():
    importados = set()
    for nodo in ast.walk(ast.parse(RUTA.read_text(encoding="utf-8"))):
        if isinstance(nodo, ast.Import):
            importados |= {a.name.split(".")[0] for a in nodo.names}
        elif isinstance(nodo, ast.ImportFrom):
            importados.add(nodo.module.split(".")[0])
    assert importados <= sys.stdlib_module_names


def test_limites_con_ejemplo_a_mano(replica):
    # Veinte registros iguales: el rango es cero y rige el mínimo de 2 veces la mediana.
    bajo, mediana, alto = replica.limites({0: [1.0] * 20})[0]
    assert (mediana - bajo, alto - mediana) == pytest.approx((math.log(2), math.log(2)))
    # Con 19 en el mes se usa el trimestre, que aquí reúne 20.
    assert replica.limites({0: [1.0] * 19, 1: [1.0]})[1][1] == 1.0
    assert replica.limites({0: [1.0] * 19}) == {}
    assert replica.cuartiles([1, 2, 3, 4]) == (1.75, 2.5, 3.25)


def test_las_familias_son_las_mismas_que_en_el_proyecto(replica):
    pares = [("a", "x"), ("b", "x"), ("b", "y"), ("c", "z"), ("d", "v"), ("d", "w")]
    propias = replica.familias(set(pares))
    for antiguos, nuevos in familias.agrupar(pares):
        nombres = {propias["viejo", c] for c in antiguos} | {propias["nuevo", c] for c in nuevos}
        assert nombres == {(f"F{nuevos[0]}", f"{min(len(antiguos), 2)} a {min(len(nuevos), 2)}")}

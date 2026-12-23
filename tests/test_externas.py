"""Pruebas de la lectura de las series externas, con archivos sintéticos."""

from pathlib import Path

import openpyxl
import pytest

from expochile import externas
from expochile.externas import ErrorExternas

CONFIG = {"hoja": "Precios", "columna": "Copper", "unidad": "($/mt)"}
CUADRO = """
<table><thead><tr><th><input type="checkbox"/></th><th>Serie</th>
<th>I.2013</th><th>II.2013</th></tr></thead>
<tr><td><input data-serie="A.1"/></td><td><a href="#">Cobre</a></td>
<td>1.117,1</td><td>98,5</td></tr>
<tr><td><input data-serie="B.2"/></td><td>Otra</td><td>1,0</td><td>2,0</td></tr></table>
"""


def _planilla(ruta: Path, unidad: str = "($/mt)") -> Path:
    libro = openpyxl.Workbook()
    hoja = libro.active
    assert hoja is not None
    hoja.title = "Precios"
    for fila in (["Título"], [None, "Oil", "Copper"], [None, "($/bbl)", unidad],
                 ["2012M01", 100, 8040.5], ["2012M02", 101, "…"], ["2012M03", 99, 8470]):  # fmt: skip
        hoja.append(fila)
    libro.save(ruta)
    return ruta


def test_lee_el_precio_mensual_y_omite_textos(tmp_path: Path) -> None:
    precio = externas.leer_precio(_planilla(tmp_path / "p.xlsx"), CONFIG)
    assert precio == [(2012, 1, 8040.5), (2012, 3, 8470.0)]


def test_rechaza_otra_unidad_o_columna(tmp_path: Path) -> None:
    ruta = _planilla(tmp_path / "p.xlsx", "($/lb)")
    with pytest.raises(ErrorExternas, match="unidad"):
        externas.leer_precio(ruta, CONFIG)
    with pytest.raises(ErrorExternas, match="columna"):
        externas.leer_precio(ruta, CONFIG | {"columna": "Lithium"})


def test_lee_el_cuadro_trimestral_con_coma_decimal() -> None:
    filas = externas.leer_cuadro(CUADRO, {"A.1": "Total cobre"})
    assert filas == [("Total cobre", 2013, 1, 1117.1), ("Total cobre", 2013, 2, 98.5)]


def test_avisa_si_falta_una_serie() -> None:
    with pytest.raises(ErrorExternas, match=r"C\.3"):
        externas.leer_cuadro(CUADRO, {"C.3": "Total"})


def test_enlace_del_banco_mundial_solo_en_su_servidor() -> None:
    config = {
        "pagina": "https://www.worldbank.org/x",
        "host": "thedocs.worldbank.org",
        "patron": r"^Mensual\.xlsx$",
    }
    bueno = '<a href="https://thedocs.worldbank.org/a/Mensual.xlsx">x</a>'
    assert externas._recurso_mundial(bueno, config).url.endswith("/a/Mensual.xlsx")
    with pytest.raises(ErrorExternas, match="enlace"):
        externas._recurso_mundial('<a href="https://otro.org/Mensual.xlsx">x</a>', config)


def test_registra_una_version_solo_si_cambia(tmp_path: Path) -> None:
    manifiesto = tmp_path / "m.csv"
    estados = [
        externas._registrar(c, "banco_central", "precios.csv", "https://x", tmp_path, manifiesto) for c in (b"a", b"a", b"b")
    ]
    assert estados == ["nuevos", "sin_cambios", "modificados"]
    assert len(manifiesto.read_text().splitlines()) == 3


def test_lee_el_cuadro_anual_y_rechaza_otra_frecuencia() -> None:
    anual = CUADRO.replace("I.2013", "2013", 1).replace("II.2013", "2014").replace("I2013", "2013")
    assert externas.leer_cuadro_anual(anual, {"A.1": "A1"}) == [("A1", 2013, 1117.1), ("A1", 2014, 98.5)]
    with pytest.raises(ErrorExternas, match="no es anual"):
        externas.leer_cuadro_anual(CUADRO, {"A.1": "A1"})
    with pytest.raises(ErrorExternas, match="no es trimestral"):
        externas.leer_cuadro(anual, {"A.1": "A1"})


def test_el_anio_incompleto_usa_los_mismos_meses() -> None:
    # 2019: 100 los primeros seis meses y 200 el resto. 2020: 150 en dos meses.
    precio = [(2019, m, 100.0 if m <= 6 else 200.0) for m in range(1, 13)]
    precio += [(2020, 1, 150.0), (2020, 2, 150.0)]
    assert externas.promedio_anual(precio, 2019, 2020, 2) == [(2019, 150.0), (2020, 225.0)]
    with pytest.raises(ErrorExternas, match="falta el precio"):
        externas.promedio_anual(precio, 2019, 2020, 3)

import zipfile

import pytest

from expochile import cli
from expochile.esquemas import ErrorEsquema, cargar, identificar, leer_encabezado

CONFIG = cargar(cli.ESQUEMAS)
ESQUEMAS = CONFIG["esquemas"]


def test_esquemas_de_19_columnas_equivalentes():
    antiguo, nuevo = ESQUEMAS["con_fob_us_ivv"], ESQUEMAS["con_fobus_ajustado_ivv"]
    assert len(antiguo) == len(nuevo) == 19
    traducido = {CONFIG["equivalencias"].get(c, c) for c in antiguo}
    assert traducido == set(nuevo)


@pytest.mark.parametrize("nombre", list(ESQUEMAS))
def test_lee_csv_y_zip(tmp_path, nombre):
    columnas = ESQUEMAS[nombre]
    contenido = ";".join(f'"{c}"' for c in columnas) + "\r\n" + ";" * 18 + "\r\n"
    suelto = tmp_path / "salidas.csv"
    suelto.write_text(contenido, encoding="utf-8")
    comprimido = tmp_path / "salidas.zip"
    with zipfile.ZipFile(comprimido, "w") as archivo:
        archivo.writestr("Año 2012.csv", contenido)
    for ruta in (suelto, comprimido):
        encabezado = leer_encabezado(ruta, CONFIG["formato"])
        assert encabezado == columnas
        assert identificar(encabezado, ESQUEMAS, ruta.name) == nombre


def test_columna_desconocida():
    columnas = [*ESQUEMAS["con_fob_us_ivv"][:-1], "PESO_NETO"]
    with pytest.raises(ErrorEsquema, match=r"Nuevas: \['PESO_NETO'\]"):
        identificar(columnas, ESQUEMAS, "salidas_2027")


def test_columna_faltante():
    with pytest.raises(ErrorEsquema, match="total: 18"):
        identificar(ESQUEMAS["con_fob_us_ivv"][:-1], ESQUEMAS, "salidas_2027")


def test_comprimido_con_dos_archivos(tmp_path):
    ruta = tmp_path / "doble.zip"
    with zipfile.ZipFile(ruta, "w") as archivo:
        archivo.writestr("a.csv", "x")
        archivo.writestr("b.csv", "x")
    with pytest.raises(ErrorEsquema, match="un solo CSV"):
        leer_encabezado(ruta, CONFIG["formato"])

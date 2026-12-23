import zipfile

import duckdb
import pytest

from expochile import cli
from expochile.esquemas import cargar
from expochile.limpieza import ErrorLimpieza, limpiar

CONFIG = cargar(cli.ESQUEMAS)
VALORES = {
    "PERIODO": "2024", "MES": "1", "COD_ADUANA_TRAMITACION": "3", "COD_TIPO_OPERACION": "200",
    "COD_REGION_ORIGEN": "", "COD_PAIS_DESTINO": "225", "ITEM_SA": "02071424",
    "FOB_US_DUSLEG": "51222,21", "FOBUS_AJUSTADO_IVV": "-0,5", "PESO_BRUTO_KG": "25060,8",
    "CANTIDAD_MERCANCIA": "24000", "COD_UNIDAD_MEDIDA": "6",
}  # fmt: skip


def escribir(tmp_path, esquema, filas, comprimido=False):
    columnas = CONFIG["esquemas"][esquema]
    lineas = [";".join(f'"{c}"' for c in columnas)]
    for cambios in filas:
        datos = VALORES | cambios
        lineas.append(";".join(datos.get(CONFIG["equivalencias"].get(c, c), "") for c in columnas))
    contenido = "\r\n".join(lineas) + "\r\n"
    ruta = tmp_path / ("a.zip" if comprimido else "a.csv")
    if comprimido:
        with zipfile.ZipFile(ruta, "w") as archivo:
            archivo.writestr("Año.csv", contenido)
    else:
        ruta.write_text(contenido, encoding="utf-8")
    return ruta


def leer(ruta, columnas):
    with duckdb.connect() as con:
        return con.read_parquet(str(ruta)).project(columnas).fetchall()


@pytest.mark.parametrize("esquema", list(CONFIG["esquemas"]))
@pytest.mark.parametrize("comprimido", [False, True])
def test_unifica_esquemas_tipos_y_vacios(tmp_path, esquema, comprimido):
    ruta = escribir(tmp_path, esquema, [{}], comprimido)
    informe = limpiar(ruta, 2024, 1, CONFIG, "abc", tmp_path / "s.parquet")
    columnas = "anio, mes, codigo, region, fob_original, fob, peso_bruto, cantidad, sha256_origen"
    esperado = (2024, 1, "02071424", None, 51222.21, -0.5, 25060.8, 24000.0, "abc")
    assert leer(tmp_path / "s.parquet", columnas) == [esperado]
    assert informe["region_vacia"] == (1, -0.5)
    assert informe["fob_negativo"] == (1, -0.5)


def test_repetir_la_limpieza_no_agrega_filas(tmp_path):
    filas = [{}, {"COD_PAIS_DESTINO": "202"}]
    ruta = escribir(tmp_path, "con_fob_us_ivv", filas)
    destino = tmp_path / "s.parquet"
    informes = [limpiar(ruta, 2024, 1, CONFIG, "abc", destino) for _ in range(2)]
    assert informes[0] == informes[1]
    assert len(leer(destino, "*")) == 2


def test_conserva_las_filas_sin_medidas(tmp_path):
    vacia = dict.fromkeys(
        ["FOB_US_DUSLEG", "FOBUS_AJUSTADO_IVV", "PESO_BRUTO_KG", "CANTIDAD_MERCANCIA", "ITEM_SA"],
        "",
    )
    ruta = escribir(tmp_path, "con_fob_us_ivv", [{}, vacia])
    informe = limpiar(ruta, 2024, 1, CONFIG, "abc", tmp_path / "s.parquet")
    assert informe["total"][0] == 2
    assert informe["sin_medidas"] == (1, 0)


@pytest.mark.parametrize(
    ("filas", "mensaje"),
    [
        ([{}, {}], "repiten las 15 dimensiones"),
        ([{"PERIODO": "2023"}], "años o meses inesperados"),
        ([{"MES": "2"}], "años o meses inesperados"),
        ([{"FOBUS_AJUSTADO_IVV": ""}], "sin valor FOB"),
        ([{"PESO_BRUTO_KG": "mil"}], "valor numérico no válido"),
    ],
)
def test_detiene_el_proceso(tmp_path, filas, mensaje):
    ruta = escribir(tmp_path, "con_fobus_ajustado_ivv", filas)
    with pytest.raises(ErrorLimpieza, match=mensaje):
        limpiar(ruta, 2024, 1, CONFIG, "abc", tmp_path / "s.parquet")
    assert not (tmp_path / "s.parquet").exists()


def test_informa_pocas_filas_sin_fob_y_repetidas_sin_codigo(tmp_path):
    filas = [{"COD_PAIS_DESTINO": str(n)} for n in range(1000)]
    sin_fob = {"FOB_US_DUSLEG": "", "FOBUS_AJUSTADO_IVV": "", "COD_PAIS_DESTINO": "9999"}
    sin_codigo = [{"ITEM_SA": ""}, {"ITEM_SA": "        "}]
    ruta = escribir(tmp_path, "con_fob_us_ivv", [*filas, sin_fob, *sin_codigo])
    informe = limpiar(ruta, 2024, 1, CONFIG, "abc", tmp_path / "s.parquet")
    assert informe["total"][0] == 1003
    assert informe["sin_fob"] == (1, 0)
    assert informe["codigo_vacio"][0] == 2


def test_avisa_si_hay_un_mes_nuevo(tmp_path):
    ruta = escribir(tmp_path, "con_fob_us_ivv", [{}, {"MES": "2"}])
    with pytest.raises(ErrorLimpieza, match="ya publica el mes 2 de 2024"):
        limpiar(ruta, 2024, 1, CONFIG, "abc", tmp_path / "s.parquet")

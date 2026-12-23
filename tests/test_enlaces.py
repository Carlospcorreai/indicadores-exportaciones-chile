import pytest

from expochile import cli, configuracion
from expochile.descarga import cargar_fuentes
from expochile.enlaces import ErrorEnlaces, hay_anio_nuevo, leer_enlaces, seleccionar

BASE = "https://www.aduana.cl/docs/"
REGLA = {
    "pagina": "p", "grupo": "g", "clave": "monto", "patron": r"\.xlsx$",
    "por_anio": True, "desde": 2019,
}  # fmt: skip


def elegir(html, regla=REGLA, anio_final=2020):
    enlaces = {"p": leer_enlaces(html, BASE + "pagina.html")}
    return seleccionar(enlaces, [regla], anio_final, "www.aduana.cl")


def test_une_el_anio_partido_y_descarta_enlaces_antiguos():
    html = """
        <a href="a_2019.xlsx">201</a><a href="a_2019.xlsx">9</a>
        <a href="/docs/a_2020.xlsx"> 2020 </a>
        <a href="vieja_2020.xlsx">(</a><a href="vieja_2020.xlsx">)</a>
        <a href="otra.pdf">2020</a>
    """
    recursos = elegir(html)
    assert [(r.clave, r.anio, r.url) for r in recursos] == [
        ("monto_2019", 2019, BASE + "a_2019.xlsx"),
        ("monto_2020", 2020, BASE + "a_2020.xlsx"),
    ]


def test_falta_un_anio():
    with pytest.raises(ErrorEnlaces, match="monto_2020: se esperaba un enlace y hay 0"):
        elegir('<a href="a.xlsx">2019</a>')


def test_dos_candidatos_para_un_anio():
    html = '<a href="a.xlsx">2019</a><a href="b.xlsx">2020</a><a href="c.xlsx">2020</a>'
    with pytest.raises(ErrorEnlaces, match=r"hay 2 \(b.xlsx, c.xlsx\)"):
        elegir(html)


def test_rechaza_otro_sitio():
    html = '<a href="https://ejemplo.cl/a.xlsx">Descargar</a>'
    with pytest.raises(ErrorEnlaces, match="enlace fuera de"):
        elegir(html, REGLA | {"por_anio": False})


def test_reglas_del_proyecto():
    """82 archivos: 15 anuales y 67 de referencia."""
    reglas = cargar_fuentes(cli.FUENTES)["reglas"]
    final = configuracion.cargar()["periodo"]["anio_final"]
    cantidad = {r["clave"]: final - r["desde"] + 1 if r["por_anio"] else 1 for r in reglas}
    assert len(cantidad) == len(reglas)
    assert cantidad["salidas"] == 15
    assert sum(cantidad.values()) == 82


def test_detecta_un_anio_nuevo_en_las_salidas():
    enlaces = {"p": leer_enlaces('<a href="a.xlsx">2021</a>', BASE + "pagina.html")}
    salidas = REGLA | {"clave": "salidas"}
    assert hay_anio_nuevo(enlaces, [salidas], 2020)
    assert not hay_anio_nuevo(enlaces, [salidas], 2021)
    assert not hay_anio_nuevo(enlaces, [REGLA], 2020)

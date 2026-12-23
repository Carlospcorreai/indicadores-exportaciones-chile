import copy

import pytest

from expochile.configuracion import ErrorConfiguracion, anios, cargar, validar

TIPOS_OFICIALES = {
    "200", "201", "202", "203", "204", "205", "206", "207",
    "210", "211", "212", "213", "216",
}  # fmt: skip


@pytest.fixture
def parametros():
    return copy.deepcopy(cargar())


def test_tipos_de_operacion_oficiales(parametros):
    tipos = parametros["exportaciones"]["tipos_operacion"]
    assert len(tipos) == 13
    assert set(tipos) == TIPOS_OFICIALES


def test_serie_de_15_anios(parametros):
    assert anios(parametros) == list(range(2012, 2027))
    assert parametros["periodo"]["ultimo_mes_anio_final"] == 11


def test_decisiones_aprobadas_del_ivu(parametros):
    ivu = parametros["ivu"]
    assert ivu["formula"] == "fisher"
    assert ivu["anio_base"] == 2012
    assert ivu["valor_base"] == 100
    assert ivu["digitos_codigo"] == 8
    assert ivu["separar_por_pais"] is True
    assert ivu["catodos_separar_por_pais"] is False


def test_falta_una_seccion(parametros):
    del parametros["exportaciones"]
    with pytest.raises(ErrorConfiguracion, match=r"falta la sección \[exportaciones\]"):
        validar(parametros)


def test_falta_una_clave(parametros):
    del parametros["ivu"]["criterios"]["atipicos_c"]
    with pytest.raises(ErrorConfiguracion, match=r"falta ivu\.criterios\.atipicos_c"):
        validar(parametros)


def test_tipo_de_operacion_repetido(parametros):
    parametros["exportaciones"]["tipos_operacion"].append("200")
    with pytest.raises(ErrorConfiguracion, match="repetidos: 200"):
        validar(parametros)


def test_tipo_de_operacion_numerico(parametros):
    parametros["exportaciones"]["tipos_operacion"][0] = 200
    with pytest.raises(ErrorConfiguracion, match="textos de 3 dígitos"):
        validar(parametros)


def test_clave_con_tipo_equivocado(parametros):
    parametros["periodo"]["anio_inicial"] = "2012"
    with pytest.raises(ErrorConfiguracion, match="anio_inicial debe ser de tipo int"):
        validar(parametros)


def test_piloto_fuera_de_la_serie(parametros):
    parametros["periodo"]["anio_piloto"] = 2011
    with pytest.raises(ErrorConfiguracion, match="anio_piloto está fuera"):
        validar(parametros)


def test_reglas_de_lectura_coherentes(parametros):
    parametros["revisiones"]["anios_mensuales"] = [2011]
    parametros["lectura"] |= {"anio_respuesta": 2012, "laspeyres_paasche_min": 1.1}
    with pytest.raises(ErrorConfiguracion) as error:
        validar(parametros)
    for texto in ("anios_mensuales", "anio_respuesta", "Laspeyres/Paasche"):
        assert texto in str(error.value)


def test_regla_de_registros_atipicos(parametros):
    regla = parametros["registros_atipicos"]
    assert regla == {
        "min_registros": 20, "veces_rango": 3.0, "factor_min": 2.0, "factor_max": 100.0,
        "ajuste_max": 20.0, "neto_bruto_max": 2.0, "cambio_medida": 2.0,
    }  # fmt: skip
    regla |= {"min_registros": 3, "veces_rango": 0.0, "factor_min": 200.0, "cambio_medida": 1.0}
    parametros["ivu"]["criterios"]["eslabones_trimestrales_todos"] = [2012]
    with pytest.raises(ErrorConfiguracion) as error:
        validar(parametros)
    for texto in ("min_registros", "veces_rango", "factor_min debe ser menor", "cambio_medida",
                  "eslabones_trimestrales_todos"):  # fmt: skip
        assert texto in str(error.value)


def test_reglas_del_precio_del_cobre(parametros):
    parametros["precio_cobre"] |= {
        "diferencia_min": 0.0, "registro_veces": 1.0, "meses_posteriores": 0,
    }  # fmt: skip
    with pytest.raises(ErrorConfiguracion) as error:
        validar(parametros)
    for clave in ("diferencia_min", "registro_veces", "meses_posteriores"):
        assert f"precio_cobre.{clave}" in str(error.value)


def test_archivo_mal_formado(tmp_path):
    ruta = tmp_path / "parametros.toml"
    ruta.write_text("[periodo\n", encoding="utf-8")
    with pytest.raises(ErrorConfiguracion, match="no es un TOML válido"):
        cargar(ruta)

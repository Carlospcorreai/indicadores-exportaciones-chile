"""Lectura y validación de config/parametros.toml."""

import tomllib
from pathlib import Path
from typing import Any

RUTA_PARAMETROS = Path(__file__).resolve().parents[2] / "config" / "parametros.toml"

CLAVES: dict[str, dict[str, type]] = {
    "periodo": {
        "anio_inicial": int,
        "anio_final": int,
        "ultimo_mes_anio_final": int,
        "anio_piloto": int,
        "anio_comparacion_piloto": int,
        "anio_sensibilidad": int,
    },
    "exportaciones": {"tipos_operacion": list},
    "validacion": {"tolerancia_usd": float},
    "revisiones": {"anios_mensuales": list},
    "lectura": {
        "anio_respuesta": int,
        "laspeyres_paasche_min": float,
        "laspeyres_paasche_max": float,
        "distancia_directa_max": float,
    },
    "registros_inverosimiles": {
        "fob_minimo": float,
        "veces_mediana": float,
        "veces_original": float,
    },
    "registros_atipicos": {
        "min_registros": int,
        "veces_rango": float,
        "factor_min": float,
        "factor_max": float,
        "ajuste_max": float,
        "neto_bruto_max": float,
        "cambio_medida": float,
    },
    "precio_cobre": {
        "diferencia_min": float,
        "parte_explicada_min": float,
        "registro_veces": float,
        "parte_sin_ajuste_min": float,
        "meses_posteriores": int,
    },
    "ivu": {
        "formula": str,
        "comparacion": str,
        "encadenamiento": str,
        "anio_base": int,
        "valor_base": float,
        "digitos_codigo": int,
        "separar_por_pais": bool,
        "catodos_separar_por_pais": bool,
        "codigos_catodos": list,
    },
    "ivu.criterios": {
        "frecuencia_celda": str,
        "eslabones_trimestrales": list,
        "eslabones_trimestrales_todos": list,
        "familias_con_prueba": list,
        "cobertura_minima": float,
        "prioridad_cantidad": list,
        "coeficiente_variacion_max": float,
        "valor_homogeneo_min": float,
        "atipicos_c": float,
        "atipicos_distancia_minima": float,
        "atipicos_min_celdas": int,
        "atipicos_valor_max": float,
        "sensibilidad_max_pp": float,
    },
    "ivu.conversiones": {},
}


class ErrorConfiguracion(ValueError):
    """La configuración está incompleta o tiene valores no válidos."""


def cargar(ruta: Path = RUTA_PARAMETROS) -> dict[str, Any]:
    """Lee los parámetros y los devuelve solo si son válidos."""
    try:
        with ruta.open("rb") as archivo:
            parametros = tomllib.load(archivo)
    except tomllib.TOMLDecodeError as error:
        raise ErrorConfiguracion(f"{ruta} no es un TOML válido: {error}") from error
    validar(parametros)
    return parametros


def anios(parametros: dict[str, Any]) -> list[int]:
    """Años de la serie, incluidos el inicial y el final."""
    periodo = parametros["periodo"]
    return list(range(periodo["anio_inicial"], periodo["anio_final"] + 1))


def validar(parametros: dict[str, Any]) -> None:
    """Lanza ErrorConfiguracion con todos los problemas encontrados."""
    errores = _errores_de_claves(parametros)
    if not errores:
        errores = _errores_de_valores(parametros)
    if errores:
        raise ErrorConfiguracion("Configuración no válida: " + "; ".join(errores))


def _errores_de_claves(parametros: dict[str, Any]) -> list[str]:
    errores = []
    for seccion, claves in CLAVES.items():
        tabla: Any = parametros
        for parte in seccion.split("."):
            tabla = tabla.get(parte) if isinstance(tabla, dict) else None
        if not isinstance(tabla, dict):
            errores.append(f"falta la sección [{seccion}]")
            continue
        for clave, tipo in claves.items():
            if clave not in tabla:
                errores.append(f"falta {seccion}.{clave}")
            # type() y no isinstance(): en Python, True también es un int.
            elif type(tabla[clave]) is not tipo:
                errores.append(f"{seccion}.{clave} debe ser de tipo {tipo.__name__}")
    return errores


def _errores_de_valores(parametros: dict[str, Any]) -> list[str]:
    errores = []
    periodo = parametros["periodo"]
    serie = anios(parametros)
    if not serie:
        errores.append("periodo.anio_inicial es posterior a periodo.anio_final")
    if not 1 <= periodo["ultimo_mes_anio_final"] <= 12:
        errores.append("periodo.ultimo_mes_anio_final debe estar entre 1 y 12")
    for clave in ("anio_piloto", "anio_comparacion_piloto", "anio_sensibilidad"):
        if serie and periodo[clave] not in serie:
            errores.append(f"periodo.{clave} está fuera de la serie")

    tipos = parametros["exportaciones"]["tipos_operacion"]
    if not tipos:
        errores.append("exportaciones.tipos_operacion está vacío")
    elif not all(isinstance(t, str) and len(t) == 3 and t.isdecimal() for t in tipos):
        errores.append("exportaciones.tipos_operacion debe tener textos de 3 dígitos")
    else:
        repetidos = sorted({t for t in tipos if tipos.count(t) > 1})
        if repetidos:
            errores.append(f"tipos de operación repetidos: {', '.join(repetidos)}")

    if parametros["validacion"]["tolerancia_usd"] < 0:
        errores.append("validacion.tolerancia_usd no puede ser negativa")

    if not set(parametros["revisiones"]["anios_mensuales"]) <= set(serie):
        errores.append("revisiones.anios_mensuales tiene años fuera de la serie")
    lectura = parametros["lectura"]
    if serie and lectura["anio_respuesta"] not in serie[1:]:
        errores.append("lectura.anio_respuesta está fuera de la serie")
    if not 0 < lectura["laspeyres_paasche_min"] < 1 < lectura["laspeyres_paasche_max"]:
        errores.append("lectura: los límites de Laspeyres/Paasche deben rodear a 1")

    for clave, valor in parametros["registros_inverosimiles"].items():
        if valor <= 0:
            errores.append(f"registros_inverosimiles.{clave} debe ser positivo")

    atipicos = parametros["registros_atipicos"]
    if atipicos["min_registros"] < 4:
        errores.append("registros_atipicos.min_registros debe ser al menos 4: usa cuartiles")
    if atipicos["veces_rango"] <= 0:
        errores.append("registros_atipicos.veces_rango debe ser positivo")
    for clave in ("factor_min", "factor_max", "ajuste_max", "neto_bruto_max", "cambio_medida"):
        if atipicos[clave] <= 1:
            errores.append(f"registros_atipicos.{clave} debe ser mayor que 1")
    if atipicos["factor_min"] >= atipicos["factor_max"]:
        errores.append("registros_atipicos.factor_min debe ser menor que factor_max")

    cobre = parametros["precio_cobre"]
    for clave in ("diferencia_min", "parte_explicada_min", "parte_sin_ajuste_min"):
        if not 0 < cobre[clave] <= 1:
            errores.append(f"precio_cobre.{clave} debe estar entre 0 y 1")
    if cobre["registro_veces"] <= 1:
        errores.append("precio_cobre.registro_veces debe ser mayor que 1")
    if cobre["meses_posteriores"] < 1:
        errores.append("precio_cobre.meses_posteriores debe ser al menos 1")

    ivu = parametros["ivu"]
    if serie and ivu["anio_base"] not in serie:
        errores.append("ivu.anio_base está fuera de la serie")
    if ivu["valor_base"] <= 0:
        errores.append("ivu.valor_base debe ser positivo")

    criterios = ivu["criterios"]
    if criterios["frecuencia_celda"] not in ("mes", "trimestre"):
        errores.append("ivu.criterios.frecuencia_celda debe ser mes o trimestre")
    if criterios["prioridad_cantidad"] != ["CANTIDAD_MERCANCIA", "PESO_BRUTO_KG"]:
        errores.append("ivu.criterios.prioridad_cantidad no corresponde al método")
    for clave in ("eslabones_trimestrales", "eslabones_trimestrales_todos"):
        if not set(criterios[clave]) <= set(serie[1:]):
            errores.append(f"ivu.criterios.{clave} tiene años fuera de la serie")
    for clave, tipo in CLAVES["ivu.criterios"].items():
        if tipo in (int, float) and criterios[clave] <= 0:
            errores.append(f"ivu.criterios.{clave} debe ser positivo")
    for clave in ("cobertura_minima", "valor_homogeneo_min", "atipicos_valor_max"):
        if criterios[clave] > 1:
            errores.append(f"ivu.criterios.{clave} debe ser una proporción")
    for unidad, regla in ivu["conversiones"].items():
        if not (len(regla) == 2 and isinstance(regla[0], str) and regla[1] > 0):
            errores.append(f"ivu.conversiones.{unidad} debe ser [unidad, factor]")
    return errores

# Indicadores de exportaciones de Chile

Proceso reproducible para descargar, limpiar y validar las operaciones de salida del Servicio Nacional de Aduanas y calcular indicadores de exportaciones que se actualizan cada mes.

**Pregunta principal:** ¿cuánto del crecimiento exportador entre 2012 y 2026 se debe a precio y cuánto a cantidad, en cobre y no cobre? El precio se aproxima con valores unitarios.

## Estado

Fase 0 terminada: estructura, configuración y pruebas del entorno. Todavía no hay datos ni resultados.

## Instalación

Requiere macOS, [`uv`](https://docs.astral.sh/uv/) y `make`.

```sh
brew install uv
make test
```

`make test` instala Python 3.13 y las librerías con las versiones de `uv.lock`, y luego ejecuta las pruebas.

## Documentos

- [`PLAN.md`](PLAN.md): preguntas, datos, arquitectura, fases y validación.
- [`METODOLOGIA_IVU.md`](METODOLOGIA_IVU.md): cálculo de los índices de valor unitario.
- [`config/parametros.toml`](config/parametros.toml): parámetros del proyecto.

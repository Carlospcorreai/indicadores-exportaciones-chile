# Indicadores de exportaciones de Chile

Proceso reproducible para descargar, limpiar y validar las operaciones de salida del Servicio Nacional de Aduanas y calcular indicadores de exportaciones que se actualizan cada mes.

**Pregunta principal:** ¿cuánto del crecimiento exportador entre 2012 y 2026 se debe a precio y cuánto a cantidad, en cobre y no cobre? El precio se aproxima con valores unitarios.

## Estado

Fase 1 terminada: descarga, manifiesto, columnas y tablas de referencia. Todavía no hay indicadores.

## Instalación

Requiere macOS, [`uv`](https://docs.astral.sh/uv/) y `make`. `bsdtar`, que abre los archivos `.rar`, viene con el sistema.

```sh
brew install uv
make test
```

`make test` instala Python 3.13 y las librerías con las versiones de `uv.lock`, y luego ejecuta las pruebas.

## Datos

```sh
make descargar
make referencias
```

`make descargar` baja unos 117 MB desde el sitio de Aduanas y puede tardar cerca de ocho minutos la primera vez. Después solo descarga lo que cambió y conserva las versiones anteriores. `make referencias` convierte códigos, clasificadores, correlaciones y tablas oficiales a Parquet.

Los datos de Aduanas quedan en `data/`, fuera del repositorio. `manifest/descargas.csv` registra la URL, la fecha y el SHA-256 de cada archivo.

## Documentos

- [`PLAN.md`](PLAN.md): preguntas, datos, arquitectura, fases y validación.
- [`METODOLOGIA_IVU.md`](METODOLOGIA_IVU.md): cálculo de los índices de valor unitario.
- [`docs/hallazgos_fase1.md`](docs/hallazgos_fase1.md): qué contienen los archivos y sus limitaciones.
- [`config/parametros.toml`](config/parametros.toml): parámetros del proyecto.

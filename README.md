# Indicadores de exportaciones de Chile

Proceso reproducible para descargar, limpiar y validar las operaciones de salida del Servicio Nacional de Aduanas y calcular indicadores de exportaciones que se actualizan cada mes.

**Pregunta principal:** ¿cuánto del crecimiento exportador entre 2012 y 2026 se debe a precio y cuánto a cantidad, en cobre y no cobre? El precio se aproxima con valores unitarios.

## Estado

Fase 4 terminada: índices de valor unitario y de cantidad, y descomposición en dólares, para 2012–2026.

Entre 2012 y 2025, 87% del aumento de las exportaciones de cobre corresponde al valor unitario y 71% del aumento de no cobre corresponde a la cantidad. Los resultados, sus variantes y sus límites están en [`docs/indices_2012_2026.md`](docs/indices_2012_2026.md).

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
make piloto
make serie
make externas
make indices
```

`make descargar` baja unos 117 MB desde el sitio de Aduanas y puede tardar cerca de ocho minutos la primera vez. Después solo descarga lo que cambió y conserva las versiones anteriores. `make referencias` convierte códigos, clasificadores, correlaciones y tablas oficiales a Parquet. `make piloto` limpia los años necesarios y escribe los resultados en `data/indicadores/piloto/`; tarda unos diez segundos. `make serie` procesa los 15 años en menos de un minuto y escribe `data/indicadores/serie/`, `docs/validacion.md` y `docs/conciliacion.md`. `make externas` descarga las dos series de contraste, del Banco Mundial y del Banco Central. `make indices` tarda cerca de un minuto con cuatro procesos, usa unos 3 GB de memoria y escribe `data/indicadores/indices/` y `docs/indices_detalle.md`.

Los datos de Aduanas quedan en `data/`, fuera del repositorio. `manifest/descargas.csv` registra la URL, la fecha y el SHA-256 de cada archivo, y `manifest/externas.csv` hace lo mismo con las series de contraste.

## Documentos

- [`PLAN.md`](PLAN.md): preguntas, datos, arquitectura, fases y validación.
- [`METODOLOGIA_IVU.md`](METODOLOGIA_IVU.md): cálculo de los índices de valor unitario.
- [`docs/hallazgos_fase1.md`](docs/hallazgos_fase1.md): qué contienen los archivos y sus limitaciones.
- [`docs/piloto_2024.md`](docs/piloto_2024.md): resultados del piloto, sensibilidad y límites.
- [`docs/serie_2012_2026.md`](docs/serie_2012_2026.md): serie, registros inverosímiles, conciliación y cobertura.
- [`docs/indices_2012_2026.md`](docs/indices_2012_2026.md): cuánto se debe a valor unitario y cuánto a cantidad.
- [`docs/indices_detalle.md`](docs/indices_detalle.md): todas las tablas de índices, variantes y contrastes.
- [`docs/conciliacion.md`](docs/conciliacion.md): diferencias anuales con Aduanas, por código.
- [`docs/validacion.md`](docs/validacion.md): contraste con las tablas oficiales.
- [`config/parametros.toml`](config/parametros.toml): parámetros del proyecto.

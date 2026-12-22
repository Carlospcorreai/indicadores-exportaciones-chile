# Indicadores de exportaciones de Chile

Proceso reproducible para descargar, limpiar y validar las operaciones de salida del Servicio Nacional de Aduanas y calcular indicadores de exportaciones que se actualizan cada mes.

**Pregunta principal:** ¿cuánto del crecimiento exportador entre 2012 y 2026 se debe a precio y cuánto a cantidad, en cobre y no cobre? El precio se aproxima con valores unitarios.

## Estado

Fase 2 terminada: piloto 2024 con limpieza, indicadores básicos, validación e índices de valor unitario contra 2023. Falta extender la serie a 2012–2026.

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
```

`make descargar` baja unos 117 MB desde el sitio de Aduanas y puede tardar cerca de ocho minutos la primera vez. Después solo descarga lo que cambió y conserva las versiones anteriores. `make referencias` convierte códigos, clasificadores, correlaciones y tablas oficiales a Parquet. `make piloto` limpia los años necesarios y escribe los resultados en `data/indicadores/piloto/` y `docs/validacion.md`; tarda unos diez segundos.

Los datos de Aduanas quedan en `data/`, fuera del repositorio. `manifest/descargas.csv` registra la URL, la fecha y el SHA-256 de cada archivo.

## Documentos

- [`PLAN.md`](PLAN.md): preguntas, datos, arquitectura, fases y validación.
- [`METODOLOGIA_IVU.md`](METODOLOGIA_IVU.md): cálculo de los índices de valor unitario.
- [`docs/hallazgos_fase1.md`](docs/hallazgos_fase1.md): qué contienen los archivos y sus limitaciones.
- [`docs/piloto_2024.md`](docs/piloto_2024.md): resultados del piloto, sensibilidad y límites.
- [`docs/validacion.md`](docs/validacion.md): contraste con las tablas oficiales.
- [`config/parametros.toml`](config/parametros.toml): parámetros del proyecto.

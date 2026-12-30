# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Índices de valor unitario (IVU) y descomposición precio/cantidad de las exportaciones de Chile, 2012–2026, con datos de Aduanas. El código, los comentarios, los documentos, los mensajes de error y los commits están en español; mantenerlo así.

## Comandos

Requiere `uv`, `make`, `bsdtar` (lo usan también las pruebas) y Quarto, solo para componer el informe.

```sh
make test                                              # todas las pruebas; no necesita data/
uv run --locked pytest tests/test_ivu.py               # un archivo
uv run --locked pytest tests/test_ivu.py::test_tabla_6_2   # una prueba
uv run --locked python -m expochile.cli esquemas       # revisa las columnas de lo descargado
```

- Orden del proceso: `descargar`, `externas`, `referencias`, `serie`, `indices`, `concentrados`, `informe`, cada uno como objetivo de `make`. `make actualizar` los ejecuta todos; `make all` agrega el piloto. Con los datos ya descargados basta repetir desde el primer paso afectado: `serie` tarda cerca de un minuto, `indices` más de dos e `informe` unos segundos.
- `make replica` compara lo publicado en `informe/datos/` con un cálculo independiente. Ejecutarlo después de cualquier cambio que toque el cálculo.
- `make concentrados` reparte la distancia de los concentrados con el Banco Central y escribe `contraste/`, que el informe cita. No entra al cálculo de los índices. `make informe` se detiene si `contraste/` quedó atrás.
- `make publicar` sube el informe compuesto a GitHub Pages con `git push`. Solo con autorización explícita del autor, igual que cualquier otra subida (`PLAN.md`, fase 6).
- Algunas pruebas de `test_tablero.py` ejecutan `informe/tablero.js` con `node` y se omiten si no está instalado.
- No hay linter configurado. Los `# fmt: skip` protegen tablas alineadas a mano.

## Arquitectura

`src/expochile/cli.py` define las rutas y encadena los pasos; los demás módulos reciben rutas y parámetros. Los errores previstos son clases `Error…` reunidas en `ERRORES`: al agregar una, incluirla ahí.

1. **Descarga** (`enlaces`, `descarga`, `externas`): lee los enlaces desde las páginas con las reglas de `config/fuentes.toml` y `config/externas.toml`. Guarda en `data/crudos/` y registra cada versión con su SHA-256 en `manifest/`. Nunca reemplaza una versión anterior; los demás pasos usan la última del manifiesto.
2. **Limpieza** (`esquemas`, `limpieza`, `referencias`): un Parquet por año en `data/limpios/salidas/`, con los dos esquemas de columnas unificados, y las tablas de Aduanas como `dim_*` y `oficial_*`. Un encabezado desconocido detiene el proceso.
3. **Base** (`base.conectar`): abre un DuckDB en memoria, registra los Parquet como vistas y crea `exportaciones` (`sql/exportaciones.sql`), de la que parte todo lo demás. Ahí se filtran los 13 tipos de operación, se clasifica cobre y no cobre, y se marca cada registro atípico en la columna `atipico`. Los parámetros llegan al SQL con `base.fijar` y se leen con `getvariable()`.
4. **Celdas** (`celdas`, `familias`; `sql/eslabon.sql`, `celdas.sql`, `clasificar_celdas.sql`): para cada par de años (eslabón) agrupa por código, país y mes o trimestre, y da a cada celda un solo `estado`: pareada, nueva o discontinuada, sin celda comparable, registro atípico o no descomponible. Así las partes suman exactamente la variación observada.
5. **Índices** (`ivu`, `indices`): `ivu.py` tiene las fórmulas puras (Fisher, LMDI, Törnqvist, Bennet). `indices.py` calcula cada eslabón en un proceso aparte, con todas las variantes, y lo reduce a sumas agregables (`Sumas`) por período y grupo; de ellas salen los índices anuales, los mensuales, la descomposición, las variantes y las sumas del tablero.
6. **Informe** (`informe`, `graficos`, `tablero`): publica tablas agregadas en `informe/datos/` y deja en `informe/` las cifras (`_variables.yml`), los cuadros (`_cuadros/`), los gráficos y el tablero. Quarto solo compone `informe.qmd`. En el navegador, `tablero.js` recalcula el Fisher de cualquier selección con las cuatro sumas de cada producto.

`serie` e `indices` usan un hilo por conexión de DuckDB, y las tablas se publican ordenadas y redondeadas para que cada corrida dé archivos idénticos. Conservar ambas cosas.

`replica/replica.py` sigue el texto de `METODOLOGIA_IVU.md` y solo usa la biblioteca estándar. No debe importar `expochile` ni otras librerías: su valor es que no comparte código.

## Lugares que deben cambiar juntos

- **Un mes o un año nuevo:** `[periodo]` en `config/parametros.toml` y las constantes del inicio de `replica/replica.py` (`ANIOS`, `ULTIMO_MES`, `TRIMESTRES`), porque la réplica no lee `config/`. Si cambia `anio_respuesta`, agregar ese año a `contraste/cochilco.csv`.
- **Un parámetro nuevo:** agregarlo también a `CLAVES` en `configuracion.py`; si no, no se valida.
- **Un cambio en los resultados:** `informe.revisar_lectura` contiene cada afirmación del texto y detiene el proceso si los datos dejan de sostenerla. Hay que reescribir el texto y la afirmación, no relajar la condición. Las pruebas exigen además que los cuadros de `README.md` y `docs/indices_2012_2026.md` coincidan con `informe/datos/`.
- **Una columna o tabla publicada nueva:** `informe.CONSULTAS` y `docs/diccionario_datos.md`, que una prueba compara con las tablas.
- **Una regla de cálculo:** `METODOLOGIA_IVU.md` y la réplica, además del código.

No editar a mano lo que genera el programa: `docs/validacion.md`, `docs/conciliacion.md` y `docs/atipicos.md` (`make serie`), `docs/indices_detalle.md` (`make indices`), e `informe/datos/` e `informe/graficos/` (`make informe`).

## Reglas del proyecto

- Los criterios de `config/parametros.toml` y `config/grupo_c.toml` se fijaron antes de ver los resultados y no se cambian después de verlos. Toda variante o regla posterior se declara como tal, con lo que ya se conocía, en `METODOLOGIA_IVU.md` y en el registro de `docs/auditoria.md`, sección 4. Conviene confirmarla en un commit antes de calcular su efecto.
- Los datos no se ajustan para que coincidan con las cifras oficiales: la diferencia se documenta. Ningún registro se elimina en silencio; cada regla informa filas y monto.
- El resultado de no cobre se muestra siempre con y sin registros atípicos.
- Decir "valor unitario" y no "precio" al describir resultados, y no atribuir causas: la descomposición es contable. El tramo 2025–2026 va aparte y es provisorio.
- Los archivos de Aduanas y la base limpia no se publican, porque su sitio reserva los derechos. Solo se versionan tablas agregadas.
- El código tiene licencia MIT; la metodología, `docs/`, el informe y los demás textos, figuras y tablas tienen todos los derechos reservados (`README.md`).

## Dónde está cada cosa

- `METODOLOGIA_IVU.md`: fórmulas, criterios y reglas de lectura. La réplica se escribió solo a partir de este texto.
- `PLAN.md`: decisiones tomadas, con su fecha, y riesgos.
- `docs/auditoria.md`: hallazgos conocidos y, en la sección 5, lo que falta decidir antes de enviar un artículo a una revista.
- `docs/replicacion.md`: qué tabla y qué paso produce cada cuadro y figura.

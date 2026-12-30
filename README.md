# Precio y cantidad en las exportaciones de Chile, 2012–2026

Autor: Carlos Correa Iñiguez

**[Ver el informe](https://carlospcorreai.github.io/indicadores-exportaciones-chile/)** · [![Pruebas](https://github.com/Carlospcorreai/indicadores-exportaciones-chile/actions/workflows/pruebas.yml/badge.svg)](https://github.com/Carlospcorreai/indicadores-exportaciones-chile/actions/workflows/pruebas.yml)

**Pregunta:** ¿cuánto del crecimiento exportador se debe a precio y cuánto a cantidad, en cobre y no cobre?

**Respuesta para 2012–2025:** el cobre creció sobre todo por valor unitario, la aproximación al precio que permiten estos datos (87% del aumento). Las demás exportaciones crecieron sobre todo por cantidad (70%). En el total, ambos efectos pesan parecido, pero el orden depende del año de inicio: desde cualquier año entre 2013 y 2021 pesa más el valor unitario.

| Cambio 2012–2025 | Cobre | No cobre | Total |
|---|---|---|---|
| En dólares FOB | 30% | 45% | 37% |
| Deflactado por el índice de valor unitario | 6% | 46% | 24% |
| Deflactado, rango según el cálculo | 6% a 7% | 32% a 46% | 17% a 24% |
| Deflactado, con todos los registros | 6% | −1% | −6% |

El valor deflactado mide volumen, con los valores unitarios de 2012. En no cobre, el cálculo principal da 46% y los otros cuatro, entre 32% y 36%. Con todos los registros baja por unas pocas cantidades imposibles, que la regla de registros atípicos excluye.

![Variación anual de las exportaciones de cobre y no cobre, separada en valor unitario, cantidad y resto. Miles de millones de US$](informe/graficos/descomposicion.svg)

*Variación anual en miles de millones de US$. 2026 compara enero a noviembre y es provisorio. Fuente: elaboración propia con datos del Servicio Nacional de Aduanas.*

## Qué hace el proyecto

1. Descarga las operaciones de salida que publica Aduanas y registra la huella SHA-256 de cada archivo.
2. Limpia 15 años de datos y los contrasta con las tablas oficiales, por código y mes.
3. Separa los registros atípicos con una regla fija y muestra siempre el resultado con y sin ellos.
4. Calcula índices de valor unitario y de cantidad (Fisher) y reparte la variación en dólares (LMDI), según el manual de índices de precios de exportación del FMI.
5. Repite el cálculo con 17 variantes y lo compara con series del Banco Mundial y del Banco Central.
6. Compone un informe web con un tablero interactivo: cada producto en dólares FOB y deflactado por su índice de valor unitario, comparado con el Banco Central y el Banco Mundial, y el cobre mes a mes con su precio internacional. Si los datos dejan de sostener una afirmación del texto, el proceso se detiene.

## Cómo ejecutarlo

Requiere `make`, [`uv`](https://docs.astral.sh/uv/), [Quarto](https://quarto.org/docs/get-started/) y `bsdtar`, que viene con macOS y en Ubuntu está en el paquete `libarchive-tools`. Usa unos 3 GB de memoria. El proceso completo se ejecutó en macOS; en Ubuntu corren las pruebas automáticas.

```sh
make test   # pruebas, sin descargar datos
make all    # todo: descarga, cálculo e informe
```

El informe queda en `informe/informe.html`. La primera descarga es de unos 117 MB.

| Comando | Qué hace |
|---|---|
| `make actualizar` | Ciclo mensual. Avisa si Aduanas publicó un mes o un año que falta en la configuración |
| `make descargar` | Descarga lo nuevo o modificado de Aduanas y conserva las versiones anteriores |
| `make externas` | Descarga las series del Banco Mundial y del Banco Central |
| `make referencias` | Convierte códigos, clasificadores y tablas oficiales |
| `make piloto` | Repite la prueba inicial, 2023–2024 |
| `make serie` | Limpia 2012–2026, valida y concilia |
| `make indices` | Calcula índices, descomposición y variantes. Tarda unos dos minutos |
| `make replica` | Recalcula la respuesta desde los archivos originales con un programa independiente |
| `make concentrados` | Reparte la distancia de los concentrados con el índice del Banco Central. No forma parte del cálculo principal |
| `make informe` | Prepara gráficos y cifras, y compone el informe |
| `make publicar` | Sube el informe ya compuesto a GitHub Pages |

## Límites

- El valor unitario también cambia con la calidad, la ley del mineral y la mezcla de productos.
- La descomposición es contable y no identifica causas.
- El cobre de los últimos meses se registra con precios provisorios.
- Los montos FOB están en dólares corrientes y el efecto valor unitario incluye la inflación internacional. El valor deflactado mide volumen; el poder de compra requeriría un índice de precios externo.
- Algunos registros traen cantidades o montos imposibles. Una regla los separa, y el índice de no cobre se muestra con y sin ellos. Su nivel es menos preciso que el del cobre.

## Documentos

- [`docs/indices_2012_2026.md`](docs/indices_2012_2026.md): resultados, sensibilidad y límites.
- [`METODOLOGIA_IVU.md`](METODOLOGIA_IVU.md): cálculo de los índices, criterios y reglas de lectura.
- [`docs/auditoria.md`](docs/auditoria.md): revisión del proceso con estándar de revista, hallazgos y pendientes.
- [`docs/replicacion.md`](docs/replicacion.md): datos, programas y tablas, para repetir los resultados.
- [`docs/atipicos.md`](docs/atipicos.md): registros atípicos por año, condición y producto.
- [`docs/diccionario_datos.md`](docs/diccionario_datos.md): columnas de cada tabla.
- [`docs/serie_2012_2026.md`](docs/serie_2012_2026.md): serie, registros inverosímiles, conciliación y cobertura.
- [`docs/piloto_2024.md`](docs/piloto_2024.md) y [`docs/hallazgos_fase1.md`](docs/hallazgos_fase1.md): prueba inicial y contenido de los archivos.
- [`docs/indices_detalle.md`](docs/indices_detalle.md), [`docs/validacion.md`](docs/validacion.md) y [`docs/conciliacion.md`](docs/conciliacion.md): tablas completas, generadas por el programa.
- [`PLAN.md`](PLAN.md): fases, decisiones y pendientes.

## Datos

Los archivos de Aduanas quedan en `data/`, fuera del repositorio, porque su sitio reserva los derechos. El repositorio incluye solo tablas agregadas, en `informe/datos/`.

El precio del cobre viene de *Commodity Price Data (The Pink Sheet)*, del Banco Mundial, con licencia CC BY 4.0. Los índices de contraste vienen de la Base de Datos Estadísticos, propiedad del Banco Central de Chile, y la cantidad de concentrados que se compara con la de Cochilco, de sus *Indicadores de Comercio Exterior*. Las comparaciones calculadas con ellos son responsabilidad exclusiva de este proyecto.

## Cómo citarlo

GitHub muestra la cita en «Cite this repository», a partir de [`CITATION.cff`](CITATION.cff).

## Licencia y derechos de autor

© 2026 Carlos Correa Iñiguez.

| Parte | Condiciones |
|---|---|
| La metodología (`METODOLOGIA_IVU.md`), el informe, `docs/`, `contraste/` y los demás textos, figuras y tablas | **Todos los derechos reservados.** Se pueden leer, enlazar, usar para verificar los resultados y citar con mención del autor y la fuente. Reproducirlos, traducirlos, adaptarlos o publicarlos en otro lugar requiere autorización escrita |
| El código: `src/`, `sql/`, `tests/`, `replica/`, `config/`, `.github/`, `Makefile`, `pyproject.toml`, `uv.lock` y, en `informe/`, `tablero.js`, `estilo.css` y `_quarto.yml` | Licencia [MIT](LICENSE) |
| Los datos de origen, incluidas las series externas que aparecen en las tablas | Condiciones de Aduanas, del Banco Mundial (CC BY 4.0), del Banco Central y de Cochilco (reproducción permitida con mención de la fuente) |

La reserva cubre la redacción y la presentación de este proyecto. No alcanza a los métodos y fórmulas en sí ni a las obras citadas, como el manual del FMI. GitHub permite a sus usuarios ver y bifurcar los repositorios públicos dentro de su servicio; eso no autoriza otros usos.

Para pedir autorización, abre un [issue](https://github.com/Carlospcorreai/indicadores-exportaciones-chile/issues).

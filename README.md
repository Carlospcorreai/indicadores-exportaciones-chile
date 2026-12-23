# Precio y cantidad en las exportaciones de Chile, 2012–2026

Autor: Carlos Correa Iñiguez

**[Ver el informe](https://carlospcorreai.github.io/indicadores-exportaciones-chile/)** · [![Pruebas](https://github.com/Carlospcorreai/indicadores-exportaciones-chile/actions/workflows/pruebas.yml/badge.svg)](https://github.com/Carlospcorreai/indicadores-exportaciones-chile/actions/workflows/pruebas.yml)

**Pregunta:** ¿cuánto del crecimiento exportador se debe a precio y cuánto a cantidad, en cobre y no cobre?

**Respuesta para 2012–2025:** el cobre creció sobre todo por valor unitario, la aproximación al precio que permiten estos datos (87% del aumento). Las demás exportaciones crecieron sobre todo por cantidad (71%). En el total, ambos efectos pesan parecido.

![Variación anual de las exportaciones de cobre y no cobre, separada en valor unitario, cantidad y resto. Miles de millones de US$](informe/graficos/descomposicion.svg)

*Variación anual en miles de millones de US$. 2026 compara enero a noviembre y es provisorio. Fuente: elaboración propia con datos del Servicio Nacional de Aduanas.*

## Qué hace el proyecto

1. Descarga las operaciones de salida que publica Aduanas y registra la huella SHA-256 de cada archivo.
2. Limpia 15 años de datos y los contrasta con las tablas oficiales, por código y mes.
3. Calcula índices de valor unitario y de cantidad (Fisher) y reparte la variación en dólares (LMDI), según el manual de índices de precios de exportación del FMI.
4. Repite el cálculo con diez variantes y lo compara con series del Banco Mundial y del Banco Central.
5. Compone un informe web con un tablero interactivo: exportaciones reales por producto, a precios de un mismo año, comparadas con el Banco Central y el Banco Mundial, y el cobre mes a mes con su precio internacional. Si los datos dejan de sostener una afirmación del texto, el proceso se detiene.

## Cómo ejecutarlo

Requiere macOS, `make`, [`uv`](https://docs.astral.sh/uv/) y [Quarto](https://quarto.org/docs/get-started/). Usa unos 3 GB de memoria.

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
| `make indices` | Calcula índices, descomposición y variantes. Tarda cerca de un minuto |
| `make informe` | Prepara gráficos y cifras, y compone el informe |
| `make publicar` | Sube el informe ya compuesto a GitHub Pages |

## Límites

- El valor unitario también cambia con la calidad, la ley del mineral y la mezcla de productos.
- La descomposición es contable y no identifica causas.
- El cobre de los últimos meses se registra con precios provisorios.
- Algunos envíos traen cantidades mal registradas. El índice de no cobre se muestra con y sin atípicos.

## Documentos

- [`docs/indices_2012_2026.md`](docs/indices_2012_2026.md): resultados, sensibilidad y límites.
- [`METODOLOGIA_IVU.md`](METODOLOGIA_IVU.md): cálculo de los índices, criterios y reglas de lectura.
- [`docs/diccionario_datos.md`](docs/diccionario_datos.md): columnas de cada tabla.
- [`docs/serie_2012_2026.md`](docs/serie_2012_2026.md): serie, registros inverosímiles, conciliación y cobertura.
- [`docs/piloto_2024.md`](docs/piloto_2024.md) y [`docs/hallazgos_fase1.md`](docs/hallazgos_fase1.md): prueba inicial y contenido de los archivos.
- [`docs/indices_detalle.md`](docs/indices_detalle.md), [`docs/validacion.md`](docs/validacion.md) y [`docs/conciliacion.md`](docs/conciliacion.md): tablas completas, generadas por el programa.
- [`PLAN.md`](PLAN.md): fases, decisiones y pendientes.

## Datos

Los archivos de Aduanas quedan en `data/`, fuera del repositorio, porque su sitio reserva los derechos. El repositorio incluye solo tablas agregadas, en `informe/datos/`.

El precio del cobre viene de *Commodity Price Data (The Pink Sheet)*, del Banco Mundial, con licencia CC BY 4.0. Los índices de contraste vienen de la Base de Datos Estadísticos, propiedad del Banco Central de Chile; las comparaciones calculadas con ellos son responsabilidad exclusiva de este proyecto.

## Licencia

El código tiene licencia [MIT](LICENSE). Los datos de origen conservan las condiciones de Aduanas, el Banco Mundial y el Banco Central.
